import hashlib
import random
import threading
import time
from collections import deque
from typing import Any, Dict, List, Optional
import httpx
from .config import get_settings
from .logging_utils import get_logger, log_event

logger = get_logger("tms_client")


class TmsError(Exception):
    """Base error for TMS client failures."""

    def __init__(self, message: str, status_code: Optional[int] = None, is_uncertain_write: bool = False):
        super().__init__(message)
        self.status_code = status_code
        self.is_uncertain_write = is_uncertain_write


class TmsValidationError(TmsError):
    """4xx non-retryable validation failure (e.g., 422 invalid pincode or Sunday slot)."""


class TmsUncertainWriteError(TmsError):
    """Write request experienced timeout / disconnect / 5xx after being sent; state on TMS is unknown."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message, status_code=status_code, is_uncertain_write=True)


class TmsNotFoundError(TmsError):
    pass


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256((api_key or "").encode("utf-8")).hexdigest()[:16]


class _PerKeyRateLimiter:
    """Thread-safe sliding-window rate limiter enforcing <= rpm requests per minute per tenant key."""

    def __init__(self, max_requests: int = 30, window_seconds: float = 60.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._buckets: Dict[str, deque] = {}

    def acquire(self, key_hash: str) -> None:
        while True:
            wait_for = 0.0
            with self._lock:
                now = time.monotonic()
                q = self._buckets.setdefault(key_hash, deque())
                cutoff = now - self.window_seconds
                while q and q[0] <= cutoff:
                    q.popleft()
                if len(q) < self.max_requests:
                    q.append(now)
                    return
                wait_for = (q[0] + self.window_seconds) - now + 0.05
            if wait_for > 0:
                time.sleep(min(wait_for, 5.0))


_shared_rate_limiter = _PerKeyRateLimiter(max_requests=30, window_seconds=60.0)


class TmsClient:
    """
    Production-grade Dellivery TMS API client.
    - Bearer tenant API key auth
    - Sliding-window 30 req/min rate limiting per tenant key
    - Bounded exponential backoff with jitter on 429 & 5xx for reads
    - Safe timeout & malformed JSON handling
    - Explicit Idempotency-Key propagation on writes
    - Raises TmsUncertainWriteError on lost responses / timeouts / 5xx during writes
      so the caller reconciles against GET /v1/shipments/{awb} before retrying.
    - Never logs API keys or raw PII.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: Optional[int] = None,
        rate_limit_rpm: Optional[int] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ):
        settings = get_settings()
        self.base_url = (base_url or settings.tms_base_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.tms_api_key
        self.key_hash = hash_api_key(self.api_key)
        self.timeout = timeout if timeout is not None else settings.tms_timeout_seconds
        self.max_retries = max_retries if max_retries is not None else settings.tms_max_retries
        self.rate_limiter = (
            _PerKeyRateLimiter(max_requests=rate_limit_rpm)
            if rate_limit_rpm and rate_limit_rpm != 30
            else _shared_rate_limiter
        )
        self._client = httpx.Client(
            base_url=self.base_url,
            timeout=httpx.Timeout(self.timeout),
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def _headers(self, idempotency_key: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    def _parse_json(self, response: httpx.Response, path: str) -> Dict[str, Any]:
        if not response.content:
            raise TmsError(f"Empty response from TMS on {path}", status_code=response.status_code)
        try:
            data = response.json()
        except Exception as exc:
            raise TmsError(f"Malformed JSON from TMS on {path}: {exc}", status_code=response.status_code) from exc
        if not isinstance(data, dict):
            raise TmsError(f"Unexpected JSON shape from TMS on {path}", status_code=response.status_code)
        return data

    def _request_read(self, method: str, path: str, params: Optional[dict] = None) -> Dict[str, Any]:
        last_err: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            self.rate_limiter.acquire(self.key_hash)
            try:
                resp = self._client.request(method, path, params=params, headers=self._headers())
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_err = exc
                log_event(logger, "WARNING", "TMS read transport error", path=path, attempt=attempt, error=type(exc).__name__)
                if attempt < self.max_retries:
                    self._sleep_backoff(attempt)
                    continue
                raise TmsError(f"TMS read failed after retries ({path}): {type(exc).__name__}") from exc

            if resp.status_code == 429:
                retry_after = self._parse_retry_after(resp.headers.get("Retry-After"))
                log_event(logger, "WARNING", "TMS rate limited (429)", path=path, attempt=attempt, retry_after=retry_after)
                if attempt < self.max_retries:
                    time.sleep(min(retry_after, 10.0))
                    continue
                raise TmsError("TMS rate limit exceeded", status_code=429)

            if resp.status_code >= 500:
                log_event(logger, "WARNING", "TMS read 5xx error", path=path, status=resp.status_code, attempt=attempt)
                if attempt < self.max_retries:
                    self._sleep_backoff(attempt)
                    continue
                raise TmsError(f"TMS 5xx on {path}", status_code=resp.status_code)

            if resp.status_code == 404:
                raise TmsNotFoundError(f"TMS resource not found: {path}", status_code=404)

            if resp.status_code >= 400:
                raise TmsValidationError(f"TMS client error {resp.status_code} on {path}", status_code=resp.status_code)

            try:
                return self._parse_json(resp, path)
            except TmsError as exc:
                last_err = exc
                log_event(logger, "WARNING", "TMS malformed read response", path=path, attempt=attempt)
                if attempt < self.max_retries:
                    self._sleep_backoff(attempt)
                    continue
                raise

        raise TmsError(f"TMS read exhausted retries on {path}: {last_err}")

    def _request_write(
        self,
        path: str,
        payload: Dict[str, Any],
        idempotency_key: str,
    ) -> Dict[str, Any]:
        """
        Execute a SINGLE write attempt with Idempotency-Key.
        If the network drops, times out, returns 5xx, or returns malformed JSON,
        raise TmsUncertainWriteError so the write-back service reconciles FIRST.
        We only retry directly inside this method on explicit 429 (rejected before execution).
        """
        for attempt in range(2):
            self.rate_limiter.acquire(self.key_hash)
            try:
                resp = self._client.post(
                    path,
                    json=payload,
                    headers=self._headers(idempotency_key=idempotency_key),
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                log_event(
                    logger,
                    "WARNING",
                    "TMS write transport/timeout error — marking uncertain",
                    path=path,
                    idem=idempotency_key,
                    error=type(exc).__name__,
                )
                raise TmsUncertainWriteError(
                    f"Write response lost on {path} ({type(exc).__name__})",
                ) from exc

            if resp.status_code == 429:
                retry_after = self._parse_retry_after(resp.headers.get("Retry-After"))
                log_event(logger, "WARNING", "TMS write rate-limited (429)", path=path, attempt=attempt)
                if attempt == 0:
                    time.sleep(min(retry_after, 10.0))
                    continue
                raise TmsError("TMS write rate limited (429)", status_code=429)

            if resp.status_code >= 500:
                log_event(
                    logger,
                    "WARNING",
                    "TMS write 5xx — marking uncertain",
                    path=path,
                    status=resp.status_code,
                    idem=idempotency_key,
                )
                raise TmsUncertainWriteError(
                    f"TMS write returned HTTP {resp.status_code} on {path}",
                    status_code=resp.status_code,
                )

            if resp.status_code == 404:
                raise TmsNotFoundError(f"TMS shipment not found on {path}", status_code=404)

            if resp.status_code >= 400:
                detail = ""
                try:
                    detail = str(resp.json().get("detail") or resp.json().get("error") or "")
                except Exception:
                    detail = ""
                raise TmsValidationError(
                    f"TMS rejected write ({resp.status_code}) on {path}" + (f": {detail}" if detail else ""),
                    status_code=resp.status_code,
                )

            try:
                return self._parse_json(resp, path)
            except TmsError as exc:
                log_event(logger, "WARNING", "TMS malformed write response — marking uncertain", path=path, idem=idempotency_key)
                raise TmsUncertainWriteError(
                    f"Malformed response after write on {path}: {exc}",
                    status_code=resp.status_code,
                ) from exc

        raise TmsUncertainWriteError(f"Write uncertain on {path}")

    @staticmethod
    def _parse_retry_after(header_val: Optional[str]) -> float:
        if not header_val:
            return 2.0
        try:
            return max(0.2, float(header_val))
        except ValueError:
            return 2.0

    @staticmethod
    def _sleep_backoff(attempt: int) -> None:
        base = min(0.35 * (2 ** attempt), 4.0)
        time.sleep(base + random.uniform(0.05, 0.25))

    # ------------------------------------------------------------------
    # Public TMS Operations
    # ------------------------------------------------------------------

    def get_ndr_page(self, status: str = "open", page: int = 1, per_page: int = 50) -> Dict[str, Any]:
        return self._request_read("GET", "/v1/ndr", params={"status": status, "page": page, "per_page": per_page})

    def fetch_all_ndr_events(self, status: str = "open", per_page: int = 50, max_pages: int = 2) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        page: Optional[int] = 1
        pages_fetched = 0
        while page is not None and pages_fetched < max_pages:
            body = self.get_ndr_page(status=status, page=page, per_page=per_page)
            items = body.get("data", [])
            if isinstance(items, list):
                results.extend(items)
            page = body.get("next_page")
            pages_fetched += 1
        return results

    def get_ndr_by_awb(self, awb: str) -> Optional[Dict[str, Any]]:
        body = self._request_read("GET", "/v1/ndr", params={"awb": awb})
        data = body.get("data", [])
        if isinstance(data, list) and data:
            return data[0]
        return None

    def get_shipment(self, awb: str) -> Dict[str, Any]:
        return self._request_read("GET", f"/v1/shipments/{awb}")

    def check_pincode(self, pincode: str) -> Dict[str, Any]:
        return self._request_read("GET", f"/v1/pincodes/{pincode}")

    def schedule_reattempt(self, awb: str, date: str, slot: str, note: str, idempotency_key: str) -> Dict[str, Any]:
        return self._request_write(
            f"/v1/shipments/{awb}/reattempt",
            {"date": date, "slot": slot, "note": note},
            idempotency_key=idempotency_key,
        )

    def update_address(
        self,
        awb: str,
        line1: str,
        landmark: str,
        city: str,
        pincode: str,
        idempotency_key: str,
    ) -> Dict[str, Any]:
        return self._request_write(
            f"/v1/shipments/{awb}/address",
            {"line1": line1, "landmark": landmark, "city": city, "pincode": pincode},
            idempotency_key=idempotency_key,
        )

    def switch_to_prepaid(self, awb: str, idempotency_key: str) -> Dict[str, Any]:
        return self._request_write(
            f"/v1/shipments/{awb}/payment-mode",
            {"mode": "prepaid"},
            idempotency_key=idempotency_key,
        )

    def mark_rto(self, awb: str, reason: str, idempotency_key: str) -> Dict[str, Any]:
        return self._request_write(
            f"/v1/shipments/{awb}/rto",
            {"reason": reason},
            idempotency_key=idempotency_key,
        )

    def mark_opt_out(self, awb: str, idempotency_key: str) -> Dict[str, Any]:
        return self._request_write(
            f"/v1/shipments/{awb}/opt-out",
            {},
            idempotency_key=idempotency_key,
        )

    def create_sandbox_ndr(
        self,
        reason_code: str,
        language: Optional[str] = None,
        customer_name: str = "Demo Customer",
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"reason_code": reason_code, "customer_name": customer_name}
        if language:
            payload["language"] = language
        key = f"sandbox-ndr-{hashlib.sha256(f'{reason_code}:{customer_name}:{time.time_ns()}'.encode()).hexdigest()[:16]}"
        return self._request_write("/v1/sandbox/ndr", payload, idempotency_key=key)

    def register_webhook(self, url: str) -> Dict[str, Any]:
        key = f"webhook-{hashlib.sha256(url.encode()).hexdigest()[:16]}"
        return self._request_write("/v1/webhooks", {"url": url}, idempotency_key=key)
