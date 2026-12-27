import json
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..audit import add_audit_log, add_timeline_event
from ..config import get_settings
from ..database import get_db
from ..models import Conversation, Message, Shipment, TimelineEvent, WriteIntent
from ..orchestrator import process_customer_message, start_conversation
from ..reminder_engine import cancel_pending_reminder
from ..schemas import (
    ChatSendMessageRequest,
    ChatStartRequest,
    HumanMessageRequest,
    HumanResolveRequest,
    HumanTakeoverRequest,
)
from ..state_machine import ConversationState
from ..tms_client import TmsClient, TmsError

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _serialize_conversation(db: Session, conv: Conversation) -> dict:
    ship = db.query(Shipment).filter(Shipment.awb == conv.awb).first()
    msgs = db.query(Message).filter(Message.conversation_id == conv.id).order_by(Message.id.asc()).all()
    writes = db.query(WriteIntent).filter(WriteIntent.conversation_id == conv.id).order_by(WriteIntent.id.desc()).all()
    timeline = db.query(TimelineEvent).filter(TimelineEvent.awb == conv.awb).order_by(TimelineEvent.id.asc()).all()

    return {
        "id": conv.id,
        "awb": conv.awb,
        "ndr_id": conv.ndr_id,
        "reason_code": conv.reason_code,
        "courier_remark": conv.courier_remark,
        "strategy": conv.strategy,
        "state": conv.state,
        "language": conv.detected_language,
        "outcome": conv.outcome,
        "pending_action": json.loads(conv.pending_action_json) if conv.pending_action_json else None,
        "collected_data": json.loads(conv.collected_data_json) if conv.collected_data_json else {},
        "human_takeover": conv.human_takeover,
        "assigned_operator": conv.assigned_operator,
        "opted_out": conv.opted_out,
        "turn_count": conv.turn_count,
        "reminder_count": conv.reminder_count,
        "cost_inr": conv.cost_inr,
        "tms_writeback_status": conv.tms_writeback_status,
        "source": conv.source,
        "initiated_at": conv.initiated_at.isoformat(),
        "resolved_at": conv.resolved_at.isoformat() if conv.resolved_at else None,
        "last_activity_at": conv.last_activity_at.isoformat(),
        "shipment": {
            "awb": ship.awb,
            "brand": ship.brand,
            "status": ship.status,
            "payment_mode": ship.payment_mode,
            "cod_amount": ship.cod_amount,
            "customer_name": ship.customer_name,
            "customer_phone_masked": ship.customer_phone_masked,
            "address_line1": ship.address_line1,
            "address_landmark": ship.address_landmark,
            "address_city": ship.address_city,
            "address_pincode": ship.address_pincode,
            "next_attempt_date": ship.next_attempt_date,
            "next_attempt_slot": ship.next_attempt_slot,
            "payment_link": ship.payment_link,
            "is_rescued": ship.is_rescued,
            "opted_out": ship.opted_out,
        } if ship else None,
        "messages": [
            {
                "id": m.id,
                "sender": m.sender,
                "text": m.text,
                "language": m.language,
                "intent": m.intent,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
        "write_intents": [
            {
                "id": w.id,
                "idempotency_key": w.idempotency_key,
                "action_type": w.action_type,
                "status": w.status,
                "attempts": w.attempts,
                "reconciled": w.reconciled,
                "last_error": w.last_error,
                "payload": json.loads(w.payload_json) if w.payload_json else {},
                "created_at": w.created_at.isoformat(),
            }
            for w in writes
        ],
        "timeline": [
            {
                "id": t.id,
                "event_type": t.event_type,
                "action_performed": t.action_performed,
                "action_status": t.action_status,
                "created_at": t.created_at.isoformat(),
            }
            for t in timeline
        ],
    }


@router.get("")
def list_conversations(db: Session = Depends(get_db)):
    convs = db.query(Conversation).order_by(Conversation.last_activity_at.desc()).limit(200).all()
    items = []
    for c in convs:
        ship = db.query(Shipment).filter(Shipment.awb == c.awb).first()
        items.append(
            {
                "id": c.id,
                "awb": c.awb,
                "brand": ship.brand if ship else "Unknown",
                "customer_name": ship.customer_name if ship else "Customer",
                "reason_code": c.reason_code,
                "state": c.state,
                "language": c.detected_language,
                "outcome": c.outcome,
                "human_takeover": c.human_takeover,
                "opted_out": c.opted_out,
                "turn_count": c.turn_count,
                "tms_writeback_status": c.tms_writeback_status,
                "source": c.source,
                "last_activity_at": c.last_activity_at.isoformat(),
            }
        )
    return {"items": items}


@router.post("/start")
def start_chat_conversation(payload: ChatStartRequest, db: Session = Depends(get_db)):
    api_key = payload.tms_api_key or get_settings().tms_api_key
    tms = TmsClient(api_key=api_key)
    try:
        # Check if shipment already exists locally; still try TMS if key present
        local_ship = db.query(Shipment).filter(Shipment.awb == payload.awb).first()
        conv, _ = start_conversation(
            db,
            awb=payload.awb,
            tms=tms,
            tms_api_key=api_key,
            source=payload.source or "chat",
            fetch_from_tms=(local_ship is None or bool(payload.tms_api_key)),
        )
    except TmsError as exc:
        raise HTTPException(status_code=502, detail=f"TMS error: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    finally:
        tms.close()
    return _serialize_conversation(db, conv)


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str, db: Session = Depends(get_db)):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return _serialize_conversation(db, conv)


@router.post("/{conversation_id}/messages")
def send_customer_message(
    conversation_id: str,
    payload: ChatSendMessageRequest,
    db: Session = Depends(get_db),
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    api_key = conv.tms_api_key_ref or get_settings().tms_api_key
    tms = TmsClient(api_key=api_key) if api_key else None
    try:
        replies = process_customer_message(db, conversation=conv, text=payload.text, tms=tms)
    finally:
        if tms:
            tms.close()
    data = _serialize_conversation(db, conv)
    data["latest_replies"] = replies
    return data


@router.post("/{conversation_id}/takeover")
def human_takeover(
    conversation_id: str,
    payload: HumanTakeoverRequest,
    db: Session = Depends(get_db),
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conv.human_takeover = True
    conv.assigned_operator = payload.operator_name
    cancel_pending_reminder(db, conv.id, reason="human_takeover")
    add_timeline_event(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="HUMAN_TAKEOVER",
        action_performed=f"Operator '{payload.operator_name}' took over; AI auto-replies paused",
        action_status="ESCALATED",
    )
    add_audit_log(
        db,
        actor=payload.operator_name,
        entity_type="conversation",
        entity_id=conv.id,
        action="HUMAN_TAKEOVER",
    )
    db.commit()
    return _serialize_conversation(db, conv)


@router.post("/{conversation_id}/human-message")
def send_human_message(
    conversation_id: str,
    payload: HumanMessageRequest,
    db: Session = Depends(get_db),
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.opted_out:
        raise HTTPException(status_code=400, detail="Cannot message an opted-out customer")
    if not conv.human_takeover:
        conv.human_takeover = True
        conv.assigned_operator = payload.operator_name
    db.add(
        Message(
            conversation_id=conv.id,
            sender="human_operator",
            text=payload.text,
            language=conv.detected_language,
            intent="human_operator_reply",
            metadata_json=json.dumps({"operator": payload.operator_name}),
        )
    )
    conv.last_activity_at = datetime.now(timezone.utc)
    add_timeline_event(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="HUMAN_MESSAGE_SENT",
        action_performed=f"Manual reply sent by {payload.operator_name}",
        action_status="INFO",
    )
    db.commit()
    return _serialize_conversation(db, conv)


@router.post("/{conversation_id}/resume")
def resume_automation(
    conversation_id: str,
    db: Session = Depends(get_db),
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if conv.opted_out:
        raise HTTPException(status_code=400, detail="Cannot resume automation for opted-out customer")
    conv.human_takeover = False
    conv.assigned_operator = None
    add_timeline_event(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="AUTOMATION_RESUMED",
        action_performed="Operator resumed AI automation",
        action_status="INFO",
    )
    db.commit()
    return _serialize_conversation(db, conv)


@router.post("/{conversation_id}/resolve")
def resolve_conversation(
    conversation_id: str,
    payload: HumanResolveRequest,
    db: Session = Depends(get_db),
):
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    now = datetime.now(timezone.utc)
    conv.state = ConversationState.RESOLVED.value
    conv.outcome = payload.outcome
    conv.is_active = False
    conv.resolved_at = now
    cancel_pending_reminder(db, conv.id, reason="resolved_by_operator")
    add_timeline_event(
        db,
        awb=conv.awb,
        conversation_id=conv.id,
        event_type="MANUAL_RESOLUTION",
        action_performed=f"Marked resolved by {payload.operator_name} ({payload.outcome})" + (f": {payload.note}" if payload.note else ""),
        action_status="RESOLVED",
    )
    db.commit()
    return _serialize_conversation(db, conv)
