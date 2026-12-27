import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..brand_policy import get_brand_policy, seed_default_brand_configs
from ..database import get_db
from ..models import BrandConfig

router = APIRouter(prefix="/api/brands", tags=["brands"])


class BrandConfigUpdate(BaseModel):
    tone: Optional[str] = Field(default=None, pattern="^(friendly|formal|concise)$")
    allowed_actions: Optional[List[str]] = None
    allowed_languages: Optional[List[str]] = None
    prepaid_enabled: Optional[bool] = None
    reminder_delay_minutes: Optional[int] = Field(default=None, ge=5, le=240)
    voice_fallback_enabled: Optional[bool] = None


def _serialize(row: BrandConfig) -> dict:
    return {
        "brand": row.brand,
        "tone": row.tone,
        "allowed_actions": json.loads(row.allowed_actions_json),
        "allowed_languages": json.loads(row.allowed_languages_json),
        "prepaid_enabled": bool(row.prepaid_enabled),
        "reminder_delay_minutes": int(row.reminder_delay_minutes),
        "voice_fallback_enabled": bool(row.voice_fallback_enabled),
        "updated_at": row.updated_at.isoformat(),
    }


@router.get("")
def list_brand_configs(db: Session = Depends(get_db)):
    seed_default_brand_configs(db)
    rows = db.query(BrandConfig).order_by(BrandConfig.brand.asc()).all()
    return {"items": [_serialize(r) for r in rows]}


@router.get("/{brand}")
def get_brand_config(brand: str, db: Session = Depends(get_db)):
    return get_brand_policy(db, brand)


@router.put("/{brand}")
def update_brand_config(brand: str, payload: BrandConfigUpdate, db: Session = Depends(get_db)):
    seed_default_brand_configs(db)
    row = db.query(BrandConfig).filter(BrandConfig.brand == brand).first()
    if not row:
        row = BrandConfig(brand=brand)
        db.add(row)
        db.flush()

    if payload.tone is not None:
        row.tone = payload.tone
    if payload.allowed_actions is not None:
        valid = [a for a in payload.allowed_actions if a in {"reattempt", "address", "prepaid", "rto"}]
        if not valid:
            raise HTTPException(status_code=400, detail="At least one allowed action is required")
        row.allowed_actions_json = json.dumps(valid)
        if "prepaid" not in valid:
            row.prepaid_enabled = False
    if payload.allowed_languages is not None:
        valid_l = [l for l in payload.allowed_languages if l in {"en", "hi", "hinglish", "ta"}]
        if not valid_l:
            raise HTTPException(status_code=400, detail="At least one allowed language is required")
        row.allowed_languages_json = json.dumps(valid_l)
    if payload.prepaid_enabled is not None:
        row.prepaid_enabled = payload.prepaid_enabled
        actions = json.loads(row.allowed_actions_json)
        if payload.prepaid_enabled and "prepaid" not in actions:
            actions.append("prepaid")
            row.allowed_actions_json = json.dumps(actions)
        elif not payload.prepaid_enabled and "prepaid" in actions:
            actions = [a for a in actions if a != "prepaid"]
            row.allowed_actions_json = json.dumps(actions)
    if payload.reminder_delay_minutes is not None:
        row.reminder_delay_minutes = payload.reminder_delay_minutes
    if payload.voice_fallback_enabled is not None:
        row.voice_fallback_enabled = payload.voice_fallback_enabled

    db.commit()
    db.refresh(row)
    return _serialize(row)
