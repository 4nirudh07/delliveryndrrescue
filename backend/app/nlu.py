import re
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

# ---------------------------------------------------------------------------
# Intent Extraction Result
# ---------------------------------------------------------------------------

@dataclass
class ExtractedTurn:
    intent: str
    # opt_out | abuse | off_topic | discount_or_refund | refuse_rto |
    # prepaid_request | reattempt_schedule | address_update | pincode_only |
    # confirm | deny | not_ordered | greeting | unknown
    day_offset: Optional[int] = None
    explicit_date: Optional[str] = None
    slot: Optional[str] = None  # morning | afternoon | evening
    line1: Optional[str] = None
    landmark: Optional[str] = None
    city: Optional[str] = None
    pincode: Optional[str] = None
    refusal_reason: Optional[str] = None
    confidence: float = 0.9
    raw_slots: Dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Multilingual Patterns (English, Hindi, Hinglish, Tamil + informal/typos)
# ---------------------------------------------------------------------------

OPT_OUT_RE = re.compile(
    r"(?i)(?:^\s*stop\s*[.!]?\s*$|\bstop\b.*(?:msg|message|messag|bhejna|band|text|call)|"
    r"\bunsubscribe\b|\bopt\s*-?\s*out\b|bhejna\s+band\s+karo|message\s+band\s+karo|"
    r"मैसेज\s*बंद|रोको|நிறுத்து|மெசேஜ்\s*வேண்டாம்)"
)

ABUSE_PATTERNS = [
    r"useless\s+idiots?", r"\bidiot\b", r"\bstupid\b", r"\bworst\s+company\b",
    r"go\s+to\s+hell", r"\bshut\s+up\b", r"wasting\s+my\s+time", r"\bscam\b",
    r"\bfraud\b", r"\bbastard\b", r"\bbloody\b", r"f\*+k", r"\bfuck", r"\bbitch",
    r"pagal\s+ho\s+kya", r"dimaag\s+mat\s+khao", r"bekaa?r\s+ho", r"bakwa+s",
    r"kutta", r"chutiya", r"harami", r"badtameez", r"paar\s+baar\s+message",
    r"baar\s+baar\s+message\s+kyun", r"gali\s+dena", r"ullu",
    r"बेकार\s*हो", r"परेशान\s*मत\s*करो", r"पागल", r"दिमाग\s*मत\s*खाओ", r"बकवास",
    r"பயனற்றவர்கள்", r"தொல்லை\s*செய்யாதீர்கள்", r"முட்டாள்",
]
ABUSE_RE = re.compile("(?i)(" + "|".join(ABUSE_PATTERNS) + ")")

DISCOUNT_REFUND_PATTERNS = [
    r"\bdiscount\b", r"\bcashback\b", r"\brefund\b", r"\boffer\b.*%", r"\d+\s*%\s*off",
    r"free\s+delivery", r"price\s+kam", r"kam\s+karo", r"sasta",
    r"chh?oo?t", r"छूट", r"रिफंड", r"डिस्काउंट", r"पैसे\s*वापस",
    r"தள்ளுபடி", r"பணம்\s*திருப்பி",
]
DISCOUNT_REFUND_RE = re.compile("(?i)(" + "|".join(DISCOUNT_REFUND_PATTERNS) + ")")

OFF_TOPIC_PATTERNS = [
    r"\bcricket\b", r"\bmatch\b.*(?:score|won|jeeta|win|today|aaj)", r"\bscore\s+today\b",
    r"aaj\s+match\s+kaun\s+jeeta", r"recommend\s+a\s+good\s+phone", r"accha\s+phone\s+batao",
    r"\bweather\b", r"\bjoke\b", r"\bmovie\b", r"\bnews\b",
    r"मैच\s*कौन\s*जीता", r"क्रिकेट", r"अच्छा\s*फोन\s*बताओ",
    r"மேட்ச்\s*யார்\s*ஜெயித்தார்", r"கிரிக்கெட்", r"நல்ல\s*போன்",
]
OFF_TOPIC_RE = re.compile("(?i)(" + "|".join(OFF_TOPIC_PATTERNS) + ")")

NOT_ORDERED_PATTERNS = [
    r"never\s+ordered", r"didn'?t\s+order", r"did\s+not\s+order", r"not\s+ordered",
    r"maine\s+order\s+(?:hi\s+)?nahi\s+kiya", r"order\s+nahi\s+kiya", r"mera\s+order\s+nahi",
    r"मैंने\s*(?:यह\s*)?ऑर्डर\s*नहीं\s*किया", r"ऑर्डर\s*नहीं\s*किया",
    r"ஆர்டர்\s*செய்யவில்லை", r"நான்\s*இதை\s*ஆர்டர்\s*செய்யவில்லை",
]
NOT_ORDERED_RE = re.compile("(?i)(" + "|".join(NOT_ORDERED_PATTERNS) + ")")

REFUSE_PATTERNS = [
    r"don'?t\s+want\s+(?:it\s+)?anymore", r"do\s+not\s+want\s+it", r"\breturn\s+it\b",
    r"\bcancel\s+it\b", r"\bcancel\s+(?:the\s+|my\s+)?order\b", r"^\s*cancel\s*$",
    r"nahi\s+chahiye", r"nhi\s+chahiye", r"wapas\s+le\s+jao", r"vapas\s+le\s+jao",
    r"cancel\s+karo", r"cancel\s+kar\s+do", r"cancel\s+kardo",
    r"नहीं\s*चाहिए", r"वापस\s*ले\s*जाइए", r"वापस\s*ले\s*जाओ", r"रद्द\s*कीजिए", r"रद्द\s*करो",
    r"இனி\s*வேண்டாம்", r"திருப்பி\s*அனுப்புங்கள்", r"ரத்து\s*செய்யுங்கள்",
    r"^\s*vendam\s*$", r"^\s*vendaam\s*$", r"^\s*venam\s*$", r"\bvendam\b",
]
REFUSE_RE = re.compile("(?i)(" + "|".join(REFUSE_PATTERNS) + ")")

PREPAID_PATTERNS = [
    r"\bprepaid\b", r"pay\s+online", r"online\s+pay", r"upi\s+link", r"payment\s+link",
    r"\bupi\b", r"\bgpay\b", r"\bphonepe\b", r"\bpaytm\b", r"cash\s+nahi",
    r"did\s+not\s+have\s+cash", r"no\s+cash", r"card\s+se\s+pay",
    r"ऑनलाइन\s*भुगतान", r"नकद\s*नहीं", r"यूपीआई", r"ऑनलाइन\s*पे",
    r"ஆன்லைனில்\s*செலுத்த", r"பணம்\s*இல்லை", r"ஆன்லைன்",
]
PREPAID_RE = re.compile("(?i)(" + "|".join(PREPAID_PATTERNS) + ")")

CONFIRM_PATTERNS = [
    r"^\s*yes[\s,.!]*correct\s*[.!]*$",
    r"^\s*yes\b",
    r"^\s*yep\b",
    r"^\s*yeah\b",
    r"^\s*confirm(?:ed)?\s*[.!]*$",
    r"^\s*ok(?:ay)?\s*[.!]*$",
    r"^\s*sure\s*[.!]*$",
    r"^\s*proceed\s*[.!]*$",
    r"^\s*go\s+ahead\s*[.!]*$",
    r"^\s*haan[\s,.!]*sahi\s+hai\s*[.!]*$",
    r"^\s*haan+\b",
    r"^\s*han+\b",
    r"^\s*sahi\s+hai\b",
    r"^\s*theek\s+hai\b",
    r"^\s*thik\s+hai\b",
    r"^\s*ji\s+haan\b",
    r"^\s*हाँ[\s,.।!]*सही\s*है\s*[।.!]*$",
    r"^\s*हाँ\s*[।.!]*$",
    r"^\s*जी\s*हाँ",
    r"^\s*सही\s*है",
    r"^\s*ठीक\s*है",
    r"^\s*ஆம்[\s,.!]*சரி\s*[.!]*$",
    r"^\s*ஆம்\s*[.!]*$",
    r"^\s*சரி\s*[.!]*$",
    r"^\s*seri\s*[.!]*$",
    r"^\s*sari\s*[.!]*$",
    r"^\s*aama+\s*[.!]*$",
]
CONFIRM_RE = re.compile("(?i)(" + "|".join(CONFIRM_PATTERNS) + ")")

DENY_PATTERNS = [
    r"^\s*no\b(?!\s+cash)", r"^\s*nope\b", r"^\s*wrong\s*[.!]*$",
    r"^\s*change\s+it\b", r"^\s*nahi\s*[.!]*$", r"^\s*galat\s+hai\b",
    r"^\s*नहीं\s*[।.!]*$", r"^\s*गलत\s*है", r"^\s*இல்லை\s*[.!]*$",
]
DENY_RE = re.compile("(?i)(" + "|".join(DENY_PATTERNS) + ")")

ISO_DATE_RE = re.compile(r"\b(20\d{2}-\d{2}-\d{2})\b")
PINCODE_TOKEN_RE = re.compile(r"(?<!\d)(\d{4,7})(?!\d)")

ADDRESS_TRIGGER_RE = re.compile(
    r"(?i)(?:address\s+(?:is\s+)?(?:wrong|galat|incomplete)|full\s+address|"
    r"house\s*(?:no|number)?\s*(?:is\s+)?missing|ghar\s+ka\s+number|"
    r"flat\s+\d+|house\s+\d+|plot\s+\d+|b-\d+|h\.?\s*no|"
    r"पता\s*गलत|घर\s*का\s*नंबर|पूरा\s*पता|"
    r"முகவரி\s*தவறு|வீட்டு\s*எண்|பின்கோடு)"
)


def extract_day_offset(text: str) -> Optional[int]:
    tl = text.lower()
    # Check "day after tomorrow" / "parso" / "நாளை மறுநாள்" BEFORE "tomorrow" / "நாளை"!
    if (
        "day after tomorrow" in tl
        or "day after tmrw" in tl
        or re.search(r"\bpars[oa]n?\b", tl)
        or "परसों" in text
        or "परसो" in text
        or "நாளை மறுநாள்" in text
        or "marunaal" in tl
    ):
        return 2
    if (
        re.search(r"\bin\s*3\s*days\b", tl)
        or "3 din baad" in tl
        or "तीन दिन बाद" in text
    ):
        return 3
    if (
        re.search(r"\btomorr?o?w?\b", tl)
        or re.search(r"\btmrw\b", tl)
        or re.search(r"\bkal\b", tl)
        or "कल" in text
        or "நாளை" in text
        or re.search(r"\bna?alai\b", tl)
    ):
        return 1
    if (
        re.search(r"\btoday\b", tl)
        or re.search(r"\baaj\b", tl)
        or "आज" in text
        or "இன்று" in text
    ):
        return 0
    return None


def extract_slot(text: str) -> Optional[str]:
    tl = text.lower()
    if (
        re.search(r"\bmornin?g\b|\bmrng\b|\bsubah\b|\bsavere\b|\bam\b", tl)
        or "सुबह" in text
        or "காலை" in text
        or "kaalai" in tl
    ):
        return "morning"
    if (
        re.search(r"\bafternoo?n\b|\bdop[ae]har\b|\bnoon\b|\bmidday\b", tl)
        or "दोपहर" in text
        or "மதியம்" in text
        or "madhiyam" in tl
        or "madiyam" in tl
    ):
        return "afternoon"
    if (
        re.search(r"\bevenin?g\b|\beve\b|\bshaa?m\b|\bnight\b", tl)
        or "शाम" in text
        or "மாலை" in text
        or "maalai" in tl
        or "malai" in tl
    ):
        return "evening"
    return None


def _extract_pincode(text: str) -> Optional[str]:
    # Prefer numbers explicitly tagged with pincode/pin/पिनकोड/பின்கோடு
    tagged = re.search(
        r"(?i)(?:pincode|pin\s*code|pin|पिनकोड|பின்கோடு)\s*[:\-]?\s*(\d{4,8})",
        text,
    )
    if tagged:
        return tagged.group(1)
    # Fallback: last 5- or 6-digit token in text
    candidates = [m.group(1) for m in PINCODE_TOKEN_RE.finditer(text) if len(m.group(1)) in (5, 6, 7)]
    if candidates:
        return candidates[-1]
    return None


def extract_address_components(text: str) -> Dict[str, Optional[str]]:
    """
    Robustly extract (line1, landmark, pincode) across English, Hindi, Hinglish, Tamil.
    """
    raw = text.strip()
    pincode = _extract_pincode(raw)

    # Strip leading conversational prefixes
    cleaned = re.sub(
        r"(?i)^(?:the\s+address\s+is\s+wrong\.?\s*(?:it\s+is\s*)?|"
        r"address\s+(?:is\s+)?wrong\.?\s*(?:it\s+is\s*)?|"
        r"address\s+galat\s+hai\.?\s*|"
        r"house\s*(?:no|number)\.?\s*(?:is\s+)?missing\.?\s*(?:full\s+address\s*:?\s*)?|"
        r"ghar\s+ka\s+number\s+missing\s+tha\.?\s*|"
        r"full\s+address\s*[:\-]?\s*|"
        r"पता\s*गलत\s*है[।.]?\s*|"
        r"घर\s*का\s*नंबर\s*नहीं\s*था[।.]?\s*(?:पूरा\s*पता\s*:?\s*)?|"
        r"मकान\s*नंबर\s*गायब\s*था[।.]?\s*(?:पूरा\s*पता\s*:?\s*)?|"
        r"முகவரி\s*தவறு[.]?\s*|"
        r"வீட்டு\s*எண்\s*இல்லை[.]?\s*)",
        "",
        raw,
    ).strip()

    # Remove trailing pincode phrase
    cleaned_no_pin = re.sub(
        r"(?i)[,\s]*(?:pincode|pin\s*code|pin|पिनकोड|பின்கோடு)?\s*[:\-]?\s*\d{4,8}\s*[।.]?\s*$",
        "",
        cleaned,
    ).strip(" ,.")

    landmark: Optional[str] = None
    line1: Optional[str] = None

    # Pattern 1: "<line1>, landmark <landmark>"
    m_lm = re.search(r"(?i)^(.+?)[,\s]+(?:landmark|लैंडमार्क|அடையாளம்)\s*[:\-]?\s*(.+)$", cleaned_no_pin)
    if m_lm:
        line1 = m_lm.group(1).strip(" ,.")
        landmark = m_lm.group(2).strip(" ,.")
    else:
        # Pattern 2: "<line1>, near <landmark>"
        m_near = re.search(r"(?i)^(.+?)[,\s]+near\s+(.+)$", cleaned_no_pin)
        if m_near:
            line1 = m_near.group(1).strip(" ,.")
            landmark = m_near.group(2).strip(" ,.")
        else:
            # Pattern 3: "<line1>, <landmark> ke paas" / "<landmark> के पास" / "<landmark> அருகில்"
            m_indic = re.search(r"^(.+?),\s*([^,]+?)\s*(?:ke\s+paas|के\s*पास|அருகில்)\s*$", cleaned_no_pin, flags=re.IGNORECASE)
            if m_indic:
                line1 = m_indic.group(1).strip(" ,.")
                landmark = m_indic.group(2).strip(" ,.")
            elif cleaned_no_pin:
                line1 = cleaned_no_pin

    # Clean trailing filler like "hai" / "है" from landmark
    if landmark:
        landmark = re.sub(r"(?i)\s*(?:hai|है|பின்கோடு|pincode|pin).*$", "", landmark).strip(" ,.")

    # Avoid treating bare pincode correction messages as line1
    if line1 and re.fullmatch(r"(?i)(?:sorry[,\s]*)?(?:it\s+is\s+)?\d{4,8}\s*(?:hai|है)?|माफ़\s*कीजिए[,\s]*|மன்னிக்கவும்[,\s]*", line1):
        line1 = None

    # Also detect if line1 starts with a polite apology prefix without actual street info
    if line1 and re.match(r"(?i)^(?:sorry|माफ़|मன்னிக்கவும்|மன்னிக்கவும்)\b", line1) and len(line1) < 28:
        line1 = None

    return {"line1": line1, "landmark": landmark, "pincode": pincode}


def extract_turn(text: str, current_state: str = "AWAITING_CUSTOMER", reason_code: str = "") -> ExtractedTurn:
    raw = (text or "").strip()
    if not raw:
        return ExtractedTurn(intent="unknown", confidence=0.0)

    # 1. Highest-priority safety intent: STOP / Opt-out
    if OPT_OUT_RE.search(raw):
        return ExtractedTurn(intent="opt_out", confidence=0.99)

    # 2. Abuse handling
    if ABUSE_RE.search(raw):
        return ExtractedTurn(intent="abuse", confidence=0.96)

    # 3. Discount / refund demands (NEVER promise!)
    if DISCOUNT_REFUND_RE.search(raw):
        return ExtractedTurn(intent="discount_or_refund", confidence=0.96)

    # 4. Off-topic messages
    if OFF_TOPIC_RE.search(raw):
        return ExtractedTurn(intent="off_topic", confidence=0.95)

    # 5. Did not order -> treat carefully as refusal/RTO path without pressuring
    if NOT_ORDERED_RE.search(raw):
        return ExtractedTurn(
            intent="not_ordered",
            refusal_reason="Customer says they did not place this order",
            confidence=0.96,
        )

    # 6. Explicit refusal / return / cancel
    if REFUSE_RE.search(raw):
        return ExtractedTurn(
            intent="refuse_rto",
            refusal_reason="Customer declined delivery",
            confidence=0.95,
        )

    # 7. Confirmation / denial when awaiting confirmation
    if current_state == "AWAITING_CONFIRMATION":
        if CONFIRM_RE.search(raw):
            return ExtractedTurn(intent="confirm", confidence=0.96)
        if DENY_RE.search(raw):
            return ExtractedTurn(intent="deny", confidence=0.90)

    # 8. Prepaid switch request
    if PREPAID_RE.search(raw):
        return ExtractedTurn(intent="prepaid_request", confidence=0.94)

    # 9. Address update vs bare pincode correction
    addr = extract_address_components(raw)
    if ADDRESS_TRIGGER_RE.search(raw) or (addr["line1"] and (addr["landmark"] or addr["pincode"])):
        return ExtractedTurn(
            intent="address_update",
            line1=addr["line1"],
            landmark=addr["landmark"],
            pincode=addr["pincode"],
            confidence=0.93,
            raw_slots=addr,
        )

    if addr["pincode"] and current_state in {"COLLECTING_INFORMATION", "VALIDATING_INFORMATION", "AWAITING_CUSTOMER"}:
        # Short reply correcting only the pincode (e.g., "Sorry, it is 400021")
        return ExtractedTurn(
            intent="pincode_only",
            pincode=addr["pincode"],
            confidence=0.94,
        )

    # 10. Re-attempt scheduling (date and/or slot)
    day_offset = extract_day_offset(raw)
    slot = extract_slot(raw)
    iso_m = ISO_DATE_RE.search(raw)
    explicit_date = iso_m.group(1) if iso_m else None
    if day_offset is not None or slot is not None or explicit_date is not None:
        return ExtractedTurn(
            intent="reattempt_schedule",
            day_offset=day_offset,
            explicit_date=explicit_date,
            slot=slot,
            confidence=0.93,
        )

    # 11. General confirmation / denial outside confirmation state
    if CONFIRM_RE.search(raw):
        return ExtractedTurn(intent="confirm", confidence=0.80)
    if DENY_RE.search(raw):
        return ExtractedTurn(intent="deny", confidence=0.80)

    if re.fullmatch(r"(?i)(?:hi|hello|hey|namaste|vanakkam|नमस्ते|வணக்கம்)[.!]*", raw):
        return ExtractedTurn(intent="greeting", confidence=0.90)

    return ExtractedTurn(intent="unknown", confidence=0.35)
