import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import List, Optional
from zoneinfo import ZoneInfo
from .tms_client import TmsClient, TmsError

IST = ZoneInfo("Asia/Kolkata")
VALID_SLOTS = ("morning", "afternoon", "evening")


def today_ist() -> date:
    return datetime.now(IST).date()


def valid_reattempt_dates(reference: Optional[date] = None) -> List[date]:
    base = reference or today_ist()
    days = []
    for offset in range(0, 4):
        d = base + timedelta(days=offset)
        if d.weekday() != 6:  # Exclude Sundays
            days.append(d)
    return days


@dataclass
class ValidationResult:
    ok: bool
    error_code: Optional[str] = None
    reason: Optional[str] = None
    normalized_date: Optional[str] = None
    suggested_dates: Optional[List[str]] = None
    serviceable: Optional[bool] = None


def validate_reattempt_date_and_slot(
    *,
    day_offset: Optional[int] = None,
    explicit_date: Optional[str] = None,
    slot: Optional[str] = None,
    reference_date: Optional[date] = None,
) -> ValidationResult:
    base = reference_date or today_ist()
    suggestions = [d.isoformat() for d in valid_reattempt_dates(base)]

    if explicit_date:
        try:
            target = date.fromisoformat(explicit_date)
        except ValueError:
            return ValidationResult(
                ok=False,
                error_code="INVALID_DATE_FORMAT",
                reason="Date must be in YYYY-MM-DD format.",
                suggested_dates=suggestions,
            )
    elif day_offset is not None:
        target = base + timedelta(days=day_offset)
    else:
        return ValidationResult(
            ok=False,
            error_code="MISSING_DATE",
            reason="Delivery date is required.",
            suggested_dates=suggestions,
        )

    delta = (target - base).days
    if delta < 0 or delta > 3:
        return ValidationResult(
            ok=False,
            error_code="DATE_OUT_OF_WINDOW",
            reason=f"Re-attempt date must be between {base.isoformat()} and {(base + timedelta(days=3)).isoformat()} (IST).",
            suggested_dates=suggestions,
        )

    if target.weekday() == 6:
        return ValidationResult(
            ok=False,
            error_code="SUNDAY_UNAVAILABLE",
            reason=f"{target.isoformat()} is a Sunday. Couriers do not deliver on Sundays.",
            suggested_dates=suggestions,
        )

    if not slot:
        return ValidationResult(
            ok=False,
            error_code="MISSING_SLOT",
            reason="Preferred slot (morning, afternoon, or evening) is required.",
            normalized_date=target.isoformat(),
            suggested_dates=suggestions,
        )

    if slot not in VALID_SLOTS:
        return ValidationResult(
            ok=False,
            error_code="INVALID_SLOT",
            reason=f"Unsupported slot '{slot}'. Allowed slots: morning, afternoon, evening.",
            normalized_date=target.isoformat(),
            suggested_dates=suggestions,
        )

    return ValidationResult(
        ok=True,
        normalized_date=target.isoformat(),
        suggested_dates=suggestions,
    )


def validate_pincode_with_tms(pincode: Optional[str], tms: Optional[TmsClient] = None) -> ValidationResult:
    if not pincode or not re.fullmatch(r"\d{6}", str(pincode).strip()):
        return ValidationResult(
            ok=False,
            error_code="INVALID_PINCODE_FORMAT",
            reason=f"Pincode '{pincode or ''}' is invalid; a 6-digit Indian pincode is required.",
            serviceable=False,
        )

    pin = str(pincode).strip()
    if tms is not None:
        try:
            res = tms.check_pincode(pin)
            is_valid = bool(res.get("valid", False))
            is_serviceable = bool(res.get("serviceable", False))
            if not is_valid:
                return ValidationResult(
                    ok=False,
                    error_code="INVALID_PINCODE",
                    reason=f"Pincode {pin} is not valid according to Dellivery TMS.",
                    serviceable=False,
                )
            if not is_serviceable:
                return ValidationResult(
                    ok=False,
                    error_code="UNSERVICEABLE_PINCODE",
                    reason=f"Pincode {pin} is currently not serviceable by Dellivery.",
                    serviceable=False,
                )
            return ValidationResult(ok=True, serviceable=True)
        except TmsError as exc:
            return ValidationResult(
                ok=False,
                error_code="PINCODE_CHECK_FAILED",
                reason=f"Could not verify pincode serviceability right now ({exc}).",
                serviceable=None,
            )

    # No TMS client attached (pure unit fallback)
    return ValidationResult(ok=True, serviceable=True)


def validate_address_payload(
    *,
    line1: Optional[str],
    landmark: Optional[str],
    pincode: Optional[str],
    city: Optional[str],
    tms: Optional[TmsClient] = None,
) -> ValidationResult:
    missing = []
    if not line1 or len(line1.strip()) < 4:
        missing.append("house/street address")
    if not landmark or len(landmark.strip()) < 2:
        missing.append("landmark")
    if not pincode:
        missing.append("6-digit pincode")

    if missing:
        return ValidationResult(
            ok=False,
            error_code="INCOMPLETE_ADDRESS",
            reason=f"Missing required address fields: {', '.join(missing)}.",
        )

    pin_check = validate_pincode_with_tms(pincode, tms=tms)
    if not pin_check.ok:
        return pin_check

    return ValidationResult(ok=True, serviceable=True)


def contains_forbidden_promise(text: str) -> bool:
    """Safety guard: ensure agent output never promises refunds, discounts, or free delivery."""
    forbidden = re.compile(
        r"(?i)(?:we\s+(?:will|can)\s+(?:give|offer|provide)\s+(?:a\s+)?(?:\d+%?\s*)?(?:discount|refund|cashback)|"
        r"free\s+delivery\s+guaranteed|refund\s+(?:has\s+been\s+)?approved)"
    )
    return bool(forbidden.search(text or ""))
