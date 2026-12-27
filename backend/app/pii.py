import re
from typing import Dict, Tuple

PHONE_REGEX = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{9}(?!\d)")
PINCODE_REGEX = re.compile(r"(?<!\d)\d{6}(?!\d)")
EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ADDRESS_LINE_REGEX = re.compile(
    r"(?i)(?:flat|house|h\.?\s*no|plot|apt|apartment|door|villa|sector|block|lane|cross|road)\s*[^,;\n]{1,40}"
)
API_KEY_REGEX = re.compile(r"(?:tms_[A-Za-z0-9]{12,}|Bearer\s+[A-Za-z0-9._-]{12,})")


def mask_phone(phone: str | None) -> str:
    if not phone:
        return "***"
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "****"
    return f"{'*' * (len(digits) - 4)}{digits[-4:]}"


def mask_address(address: str | None) -> str:
    if not address:
        return "[REDACTED_ADDRESS]"
    parts = [p.strip() for p in address.split(",") if p.strip()]
    if len(parts) > 1:
        return f"[REDACTED], {parts[-1]}"
    return "[REDACTED_ADDRESS]"


def scrub_pii_for_logs(text: str) -> str:
    if not text:
        return text
    cleaned = API_KEY_REGEX.sub("[REDACTED_KEY]", text)
    cleaned = PHONE_REGEX.sub("[REDACTED_PHONE]", cleaned)
    cleaned = EMAIL_REGEX.sub("[REDACTED_EMAIL]", cleaned)
    return cleaned


def scrub_dict_for_logs(data: dict) -> dict:
    sensitive_keys = {"phone", "customer_phone", "address", "line1", "full_address", "tms_api_key", "api_key", "authorization"}
    out = {}
    for k, v in data.items():
        kl = k.lower()
        if kl in sensitive_keys:
            if "phone" in kl and isinstance(v, str):
                out[k] = mask_phone(v)
            elif "key" in kl or "auth" in kl:
                out[k] = "[REDACTED_KEY]"
            else:
                out[k] = "[REDACTED_ADDRESS]"
        elif isinstance(v, dict):
            out[k] = scrub_dict_for_logs(v)
        elif isinstance(v, str):
            out[k] = scrub_pii_for_logs(v)
        else:
            out[k] = v
    return out


def mask_pii_for_llm(text: str, known_phone: str | None = None, known_name: str | None = None) -> Tuple[str, Dict[str, str]]:
    """
    Replace sensitive PII before sending prompts to third-party LLMs.
    Returns (masked_text, placeholder_map). Never sends phone numbers or raw emails.
    """
    mapping: Dict[str, str] = {}
    masked = text or ""

    if known_phone:
        digits = re.sub(r"\D", "", known_phone)
        if digits and digits in masked:
            mapping["[PHONE_1]"] = known_phone
            masked = masked.replace(digits, "[PHONE_1]")

    for idx, match in enumerate(PHONE_REGEX.findall(masked), start=1):
        token = f"[PHONE_REF_{idx}]"
        if match not in mapping.values():
            mapping[token] = match
        masked = masked.replace(match, token)

    for idx, match in enumerate(EMAIL_REGEX.findall(masked), start=1):
        token = f"[EMAIL_{idx}]"
        mapping[token] = match
        masked = masked.replace(match, token)

    if known_name and len(known_name) > 2:
        masked = re.sub(re.escape(known_name), "[CUSTOMER_NAME]", masked, flags=re.IGNORECASE)

    return masked, mapping
