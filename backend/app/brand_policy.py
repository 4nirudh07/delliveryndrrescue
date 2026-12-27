import json
import uuid
from typing import Dict, List
from sqlalchemy.orm import Session
from .models import BrandConfig

DEFAULT_ACTIONS = ["reattempt", "address", "prepaid", "rto"]
DEFAULT_LANGUAGES = ["en", "hi", "hinglish", "ta"]

PILOT_BRAND_DEFAULTS: List[Dict] = [
    {"brand": "Wakefit", "tone": "formal", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "Plum", "tone": "friendly", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "boAt", "tone": "friendly", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "Sugar Cosmetics", "tone": "friendly", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "Mamaearth", "tone": "friendly", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "Bewakoof", "tone": "concise", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "Lenskart Lite", "tone": "formal", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "Bombay Shaving Co", "tone": "concise", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "Snitch", "tone": "concise", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
    {"brand": "The Souled Store", "tone": "friendly", "prepaid_enabled": True, "allowed_languages": ["en", "hi", "hinglish", "ta"]},
]


def seed_default_brand_configs(db: Session) -> None:
    existing = {b.brand for b in db.query(BrandConfig).all()}
    added = 0
    for item in PILOT_BRAND_DEFAULTS:
        if item["brand"] not in existing:
            db.add(
                BrandConfig(
                    brand=item["brand"],
                    tone=item["tone"],
                    allowed_actions_json=json.dumps(DEFAULT_ACTIONS),
                    allowed_languages_json=json.dumps(item["allowed_languages"]),
                    prepaid_enabled=item["prepaid_enabled"],
                    reminder_delay_minutes=30,
                    voice_fallback_enabled=True,
                )
            )
            added += 1
    if added:
        db.commit()


def get_brand_policy(db: Session, brand: str | None) -> Dict:
    default = {
        "brand": brand or "Default",
        "tone": "friendly",
        "allowed_actions": list(DEFAULT_ACTIONS),
        "allowed_languages": list(DEFAULT_LANGUAGES),
        "prepaid_enabled": True,
        "reminder_delay_minutes": 30,
        "voice_fallback_enabled": True,
    }
    if not brand:
        return default
    row = db.query(BrandConfig).filter(BrandConfig.brand == brand).first()
    if not row:
        return default
    try:
        actions = json.loads(row.allowed_actions_json) if row.allowed_actions_json else list(DEFAULT_ACTIONS)
    except Exception:
        actions = list(DEFAULT_ACTIONS)
    try:
        langs = json.loads(row.allowed_languages_json) if row.allowed_languages_json else list(DEFAULT_LANGUAGES)
    except Exception:
        langs = list(DEFAULT_LANGUAGES)
    return {
        "brand": row.brand,
        "tone": row.tone or "friendly",
        "allowed_actions": actions,
        "allowed_languages": langs,
        "prepaid_enabled": bool(row.prepaid_enabled) and ("prepaid" in actions),
        "reminder_delay_minutes": int(row.reminder_delay_minutes or 30),
        "voice_fallback_enabled": bool(row.voice_fallback_enabled),
    }
