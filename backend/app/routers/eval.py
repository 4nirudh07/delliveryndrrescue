from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..logging_utils import get_logger, log_event
from ..models import Conversation
from ..orchestrator import process_customer_message, start_conversation
from ..schemas import (
    EvalMessageItem,
    EvalSendMessageRequest,
    EvalSendMessageResponse,
    EvalStartRequest,
    EvalStartResponse,
)
from ..tms_client import TmsClient, TmsError

logger = get_logger("eval_router")
router = APIRouter(prefix="/api/eval", tags=["evaluation"])


def _require_eval_enabled():
    if not get_settings().enable_eval_endpoints:
        raise HTTPException(status_code=404, detail="Evaluation endpoints are disabled")


@router.post("/conversations", response_model=EvalStartResponse)
def eval_start_conversation(payload: EvalStartRequest, db: Session = Depends(get_db)):
    _require_eval_enabled()
    tms = TmsClient(api_key=payload.tms_api_key)
    try:
        conv, msgs = start_conversation(
            db,
            awb=payload.awb,
            tms=tms,
            tms_api_key=payload.tms_api_key,
            source="eval",
            fetch_from_tms=True,
        )
    except TmsError as exc:
        log_event(logger, "ERROR", "Eval start TMS failure", awb=payload.awb, error=str(exc))
        raise HTTPException(status_code=502, detail=f"TMS lookup failed: {exc}") from exc
    finally:
        tms.close()

    return EvalStartResponse(
        conversation_id=conv.id,
        messages=[EvalMessageItem(text=m) for m in msgs],
    )


@router.post("/conversations/{conversation_id}/messages", response_model=EvalSendMessageResponse)
def eval_send_message(
    conversation_id: str,
    payload: EvalSendMessageRequest,
    db: Session = Depends(get_db),
):
    _require_eval_enabled()
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    api_key = conv.tms_api_key_ref or get_settings().tms_api_key
    tms = TmsClient(api_key=api_key) if api_key else None
    try:
        replies = process_customer_message(
            db,
            conversation=conv,
            text=payload.text,
            tms=tms,
        )
    finally:
        if tms:
            tms.close()

    return EvalSendMessageResponse(
        messages=[EvalMessageItem(text=r) for r in replies],
    )
