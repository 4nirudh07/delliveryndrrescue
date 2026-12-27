import json
from typing import Any, Dict, Optional
import httpx
from .config import get_settings
from .logging_utils import get_logger, log_event
from .pii import mask_pii_for_llm

logger = get_logger("llm_service")


class LLMService:
    """
    Provider-independent LLM adapter.
    - Always masks PII (phone numbers, emails, customer name) before sending any prompt externally.
    - Supports OpenAI-compatible JSON mode or Google Gemini REST API when configured via env.
    - When LLM_PROVIDER=none or no key is set, gracefully returns None so the deterministic
      NLU & template engine handles the turn at ₹0 LLM cost and 100% predictability.
    """

    def __init__(self):
        settings = get_settings()
        self.provider = (settings.llm_provider or "none").strip().lower()
        self.api_key = (settings.llm_api_key or "").strip()
        self.model = (settings.llm_model or "").strip()

    @property
    def enabled(self) -> bool:
        return self.provider in {"openai", "gemini"} and bool(self.api_key)

    def extract_structured_intent(
        self,
        *,
        customer_text: str,
        current_state: str,
        reason_code: str,
        language: str,
        known_phone: Optional[str] = None,
        known_name: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if not self.enabled:
            return None

        masked_text, _ = mask_pii_for_llm(customer_text, known_phone=known_phone, known_name=known_name)
        system_prompt = (
            "You are an intent extraction module for Dellivery NDR Rescue. "
            "Extract JSON only with keys: intent, slot, day_offset, line1, landmark, pincode, "
            "city, confidence. Never fabricate values. Allowed intents: "
            "opt_out, abuse, off_topic, discount_or_refund, refuse_rto, prepaid_request, "
            "reattempt_schedule, address_update, pincode_only, confirm, deny, greeting, unknown."
        )
        user_prompt = (
            f"State: {current_state}\nReason: {reason_code}\nLanguage: {language}\n"
            f"Customer message (PII masked): {masked_text}"
        )

        try:
            if self.provider == "openai":
                model = self.model or "gpt-4o-mini"
                with httpx.Client(timeout=8.0) as client:
                    resp = client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {self.api_key}"},
                        json={
                            "model": model,
                            "response_format": {"type": "json_object"},
                            "temperature": 0,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                        },
                    )
                    resp.raise_for_status()
                    content = resp.json()["choices"][0]["message"]["content"]
                    return json.loads(content)

            if self.provider == "gemini":
                model = self.model or "gemini-2.0-flash"
                with httpx.Client(timeout=8.0) as client:
                    resp = client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                        params={"key": self.api_key},
                        json={
                            "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                            "generationConfig": {"responseMimeType": "application/json", "temperature": 0},
                        },
                    )
                    resp.raise_for_status()
                    text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(text)
        except Exception as exc:
            log_event(logger, "WARNING", "LLM extraction fallback to deterministic NLU", provider=self.provider, error=type(exc).__name__)
            return None

        return None
