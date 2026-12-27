from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Conversation, VoiceCallLog
from ..voice_service import trigger_voice_fallback

router = APIRouter(prefix="/api/voice", tags=["voice"])


class VoiceTriggerRequest(BaseModel):
    to_phone: Optional[str] = None


@router.get("/calls")
def list_voice_calls(db: Session = Depends(get_db)):
    rows = db.query(VoiceCallLog).order_by(VoiceCallLog.created_at.desc()).limit(100).all()
    return {
        "items": [
            {
                "id": r.id,
                "conversation_id": r.conversation_id,
                "awb": r.awb,
                "phone_masked": r.phone_masked,
                "language": r.language,
                "provider": r.provider,
                "status": r.status,
                "script_text": r.script_text,
                "external_call_sid": r.external_call_sid,
                "error_message": r.error_message,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/trigger/{conversation_id}")
def trigger_voice_call(
    conversation_id: str,
    payload: VoiceTriggerRequest = VoiceTriggerRequest(),
    db: Session = Depends(get_db),
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.opted_out:
        raise HTTPException(status_code=400, detail="Cannot call an opted-out customer")

    row = trigger_voice_fallback(
        db,
        conv,
        to_phone_override=payload.to_phone,
        actor="ops_desk",
    )
    return {
        "id": row.id,
        "conversation_id": row.conversation_id,
        "awb": row.awb,
        "phone_masked": row.phone_masked,
        "language": row.language,
        "provider": row.provider,
        "status": row.status,
        "script_text": row.script_text,
        "external_call_sid": row.external_call_sid,
        "error_message": row.error_message,
        "created_at": row.created_at.isoformat(),
    }
