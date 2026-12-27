import re

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
TAMIL_RE = re.compile(r"[\u0B80-\u0BFF]")

HINGLISH_MARKERS = {
    "haan", "han", "ha", "nahi", "nhi", "nai", "naa", "kal", "parso", "parson", "aaj",
    "subah", "dopahar", "dopehar", "shaam", "sham", "raat", "bhej", "bhejo", "bhejna",
    "chahiye", "chaiye", "chahie", "ghar", "paas", "pas", "galat", "sahi", "theek", "thik",
    "mera", "meri", "mere", "main", "mai", "mein", "tha", "thi", "the", "hai", "hain",
    "karo", "kardo", "kar", "karna", "kr", "kya", "kyun", "kyu", "abhi", "wapas", "vapas",
    "le", "jao", "jaye", "jayega", "aa", "aao", "aaja", "aajao", "bhaiya", "bhai", "ji",
    "band", "dimaag", "bekaar", "bekar", "pagal", "mat", "khao", "baar", "tujhe", "tum",
    "aap", "mera", "toh", "to", "phir", "fir", "pehle", "pahle", "lunga", "lungi", "loonga",
    "milega", "mil", "paisa", "paise", "nakad", "nahin", "mat", "accha", "acha", "batao",
    "kaun", "jeeta", "maine", "kiya", "radd", "ab", "se", "ko", "ke", "ka", "ki", "pe",
    "par", "ho", "raha", "hoon", "hun", "hu", "sakta", "sakti", "mujhe", "kardo", "do",
    "dedo", "de", "ja", "yeh", "ye", "woh", "wo", "yahan", "wahan", "gharpe", "aunga",
    "baje", "waapis", "nakli", "samajh", "ruk", "dijiye", "bataiye", "kripya", "chhoot",
    "pata", "makaan", "gali", "mandir", "bilkul", "shukriya",
}

ROMAN_TAMIL_MARKERS = {
    "seri", "sari", "vendam", "vendaam", "venum", "vaenum", "naalai", "nalai",
    "marunaal", "kaalai", "kalai", "madhiyam", "madiyam", "maalai", "malai",
    "annupu", "anuppunga", "anuppu", "vanga", "vaanga", "illa", "illai", "aama",
    "aamaam", "amaa", "romba", "nandri", "enna", "enga", "eppo", "mudiyathu",
    "thappu", "mugavari", "kudunga", "iruku", "irukku", "panna", "pannunga",
    "podhum", "tholla", "venam", "venda", "vendum", "thiruppi", "rathu",
}

STRONG_ENGLISH_MARKERS = {
    "the", "is", "are", "was", "were", "please", "deliver", "tomorrow", "morning",
    "afternoon", "evening", "address", "wrong", "missing", "house", "landmark",
    "pincode", "never", "ordered", "cancel", "return", "want", "anymore", "sorry",
    "missed", "travelling", "traveling", "cash", "online", "instead", "send",
    "discount", "refund", "useless", "idiots", "worst", "hell", "wasting",
    "cricket", "score", "recommend", "phone", "today", "good", "correct", "yes",
    "sure", "okay", "ok", "thanks", "thank", "can", "could", "would", "will",
    "day", "after", "call", "switched", "off", "accept", "give", "works", "come",
}

SHORT_NEUTRAL_TOKENS = {"stop", "ok", "okay", "hi", "hello", "hey", "yes", "no", "1", "2", "3"}


def detect_language(text: str, current_language: str = "en") -> str:
    """
    Detect customer language among: 'en', 'hi', 'hinglish', 'ta'.
    Handles:
    - Devanagari script -> 'hi'
    - Tamil script -> 'ta'
    - Romanized Hindi (Hinglish) -> 'hinglish'
    - Romanized Tamil -> 'ta'
    - English -> 'en'
    - Neutral short words (e.g. 'STOP', pincode digits) -> preserve current_language
    """
    if not text or not text.strip():
        return current_language or "en"

    raw = text.strip()
    if DEVANAGARI_RE.search(raw):
        return "hi"
    if TAMIL_RE.search(raw):
        return "ta"

    # Keep current language for pure numeric/pincode replies or bare "STOP"
    cleaned_alpha = re.sub(r"[^a-zA-Z\s]", " ", raw.lower())
    tokens = [t for t in cleaned_alpha.split() if t]
    if not tokens:
        return current_language or "en"

    if len(tokens) == 1 and tokens[0] == "stop":
        return current_language or "en"

    token_set = set(tokens)
    # Count exact matches excluding ambiguous words that exist in both English & Hinglish ("to", "do", "me", "hi", "on", "no")
    hi_strong = HINGLISH_MARKERS - {"to", "do", "no", "ha", "pe", "le", "de", "ja", "se", "ka", "ki", "ko", "ke", "ab", "aa", "ho", "hi", "hu"}
    hi_hits = len(token_set & hi_strong)
    hi_soft_hits = len(token_set & HINGLISH_MARKERS)
    ta_hits = len(token_set & ROMAN_TAMIL_MARKERS)
    en_hits = len(token_set & STRONG_ENGLISH_MARKERS)

    if ta_hits >= 1 and ta_hits >= hi_hits:
        return "ta"

    # Mixed Hinglish phrases often include English address/order words alongside Hindi connectors
    if hi_hits >= 1:
        # e.g. "Sorry, 411021 hai", "Address galat hai", "Discount do toh le lunga", "Haan sahi hai"
        if "sorry" in token_set and hi_hits == 1 and "hai" in token_set:
            return "hinglish"
        return "hinglish"

    if "sorry" in token_set and re.search(r"\b\d{5,6}\b", raw) and current_language in {"hinglish", "hi", "ta"}:
        # Preserve Hinglish on short corrections like "Sorry, 400021" if we know they're speaking Hinglish
        if "it is" not in raw.lower():
            return current_language

    if en_hits >= 1 and hi_soft_hits <= 1:
        return "en"

    if hi_soft_hits >= 2:
        return "hinglish"

    return current_language or "en"


def normalize_preferred_language(pref: str | None) -> str:
    if not pref:
        return "en"
    p = pref.strip().lower()
    if p in {"en", "english"}:
        return "en"
    if p in {"hi", "hindi"}:
        return "hi"
    if p in {"hinglish", "hi-en"}:
        return "hinglish"
    if p in {"ta", "tamil"}:
        return "ta"
    return "en"
