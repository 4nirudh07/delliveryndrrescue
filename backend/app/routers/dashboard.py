import json
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..metrics import compute_dashboard_metrics
from ..models import AuditLog, Conversation, NdrEvent, ReminderJob, Shipment, TimelineEvent, WriteIntent

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard/overview")
def get_overview(db: Session = Depends(get_db)):
    return compute_dashboard_metrics(db)


@router.get("/shipments")
def list_shipments(
    status: Optional[str] = Query(default=None),
    language: Optional[str] = Query(default=None),
    reason: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(Shipment)
    if search:
        pat = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Shipment.awb.ilike(pat),
                Shipment.customer_name.ilike(pat),
                Shipment.brand.ilike(pat),
                Shipment.address_city.ilike(pat),
            )
        )

    shipments = q.order_by(Shipment.last_activity_at.desc()).all()
    rows = []
    for s in shipments:
        latest_ndr = (
            db.query(NdrEvent)
            .filter(NdrEvent.awb == s.awb)
            .order_by(NdrEvent.id.desc())
            .first()
        )
        latest_conv = (
            db.query(Conversation)
            .filter(Conversation.awb == s.awb)
            .order_by(Conversation.initiated_at.desc())
            .first()
        )
        ndr_reason = latest_conv.reason_code if latest_conv else (latest_ndr.reason_code if latest_ndr else "UNKNOWN")
        conv_lang = latest_conv.detected_language if latest_conv else (s.preferred_language or "unknown")
        conv_status = latest_conv.state if latest_conv else "NOT_STARTED"
        resolution_status = (
            latest_conv.outcome
            if latest_conv and latest_conv.outcome
            else ("RESCUED" if s.is_rescued else ("RTO_CONFIRMED" if s.status == "RTO_CONFIRMED" else "PENDING"))
        )

        # Filters
        if reason and reason != "ALL" and ndr_reason != reason:
            continue
        if language and language != "ALL" and conv_lang != language:
            continue
        if status and status != "ALL":
            st = status.upper()
            if st == "PENDING" and conv_status not in {"NOT_STARTED", "INITIATED"}:
                continue
            elif st == "CONTACTED" and conv_status not in {"CONTACTED", "AWAITING_CUSTOMER", "COLLECTING_INFORMATION", "VALIDATING_INFORMATION", "AWAITING_CONFIRMATION", "WRITEBACK_PENDING"}:
                continue
            elif st == "RESOLVED" and conv_status != "RESOLVED" and not s.is_rescued:
                continue
            elif st == "ESCALATED" and not (conv_status == "ESCALATED" or (latest_conv and latest_conv.human_takeover)):
                continue
            elif st == "RTO" and resolution_status != "RTO_CONFIRMED" and s.status != "RTO_CONFIRMED":
                continue
            elif st == "OPTED_OUT" and not (s.opted_out or conv_status == "OPTED_OUT"):
                continue

        rows.append(
            {
                "awb": s.awb,
                "customer_name": s.customer_name,
                "customer_phone_masked": s.customer_phone_masked,
                "brand": s.brand,
                "city": s.address_city,
                "pincode": s.address_pincode,
                "cod_amount": s.cod_amount,
                "payment_mode": s.payment_mode,
                "shipment_status": s.status,
                "ndr_reason": ndr_reason,
                "courier_remark": latest_ndr.courier_remark if latest_ndr else None,
                "language": conv_lang,
                "conversation_id": latest_conv.id if latest_conv else None,
                "conversation_status": conv_status,
                "resolution_status": resolution_status,
                "human_takeover": bool(latest_conv.human_takeover) if latest_conv else False,
                "is_rescued": bool(s.is_rescued),
                "opted_out": bool(s.opted_out),
                "tms_writeback_status": latest_conv.tms_writeback_status if latest_conv else "NONE",
                "last_activity_at": (latest_conv.last_activity_at if latest_conv else s.last_activity_at).isoformat(),
            }
        )

    total = len(rows)
    return {"total": total, "items": rows[offset : offset + limit]}


@router.get("/shipments/{awb}")
def get_shipment_detail(awb: str, db: Session = Depends(get_db)):
    s = db.query(Shipment).filter(Shipment.awb == awb).first()
    if not s:
        raise HTTPException(status_code=404, detail="Shipment not found")

    ndrs = db.query(NdrEvent).filter(NdrEvent.awb == awb).order_by(NdrEvent.id.desc()).all()
    convs = db.query(Conversation).filter(Conversation.awb == awb).order_by(Conversation.initiated_at.desc()).all()
    timeline = db.query(TimelineEvent).filter(TimelineEvent.awb == awb).order_by(TimelineEvent.id.asc()).all()
    writes = db.query(WriteIntent).filter(WriteIntent.awb == awb).order_by(WriteIntent.id.desc()).all()
    reminders = db.query(ReminderJob).filter(ReminderJob.awb == awb).all()

    return {
        "shipment": {
            "awb": s.awb,
            "brand": s.brand,
            "status": s.status,
            "payment_mode": s.payment_mode,
            "cod_amount": s.cod_amount,
            "customer_name": s.customer_name,
            "customer_phone_masked": s.customer_phone_masked,
            "preferred_language": s.preferred_language,
            "address": {
                "line1": s.address_line1,
                "landmark": s.address_landmark,
                "city": s.address_city,
                "pincode": s.address_pincode,
            },
            "next_attempt": {"date": s.next_attempt_date, "slot": s.next_attempt_slot} if s.next_attempt_date else None,
            "payment_link": s.payment_link,
            "opted_out": s.opted_out,
            "is_rescued": s.is_rescued,
            "items": json.loads(s.items_json) if s.items_json else [],
            "last_activity_at": s.last_activity_at.isoformat(),
        },
        "ndr_events": [
            {
                "ndr_id": n.ndr_id,
                "reason_code": n.reason_code,
                "courier_remark": n.courier_remark,
                "attempt_no": n.attempt_no,
                "attempted_at": n.attempted_at,
                "status": n.status,
            }
            for n in ndrs
        ],
        "conversations": [
            {
                "id": c.id,
                "state": c.state,
                "language": c.detected_language,
                "outcome": c.outcome,
                "human_takeover": c.human_takeover,
                "tms_writeback_status": c.tms_writeback_status,
                "cost_inr": c.cost_inr,
                "initiated_at": c.initiated_at.isoformat(),
            }
            for c in convs
        ],
        "timeline": [
            {
                "id": t.id,
                "event_type": t.event_type,
                "action_performed": t.action_performed,
                "action_status": t.action_status,
                "conversation_id": t.conversation_id,
                "metadata": json.loads(t.metadata_json) if t.metadata_json else None,
                "created_at": t.created_at.isoformat(),
            }
            for t in timeline
        ],
        "write_intents": [
            {
                "id": w.id,
                "idempotency_key": w.idempotency_key,
                "action_type": w.action_type,
                "payload": json.loads(w.payload_json) if w.payload_json else {},
                "status": w.status,
                "attempts": w.attempts,
                "reconciled": w.reconciled,
                "last_http_status": w.last_http_status,
                "last_error": w.last_error,
                "created_at": w.created_at.isoformat(),
                "confirmed_at": w.confirmed_at.isoformat() if w.confirmed_at else None,
            }
            for w in writes
        ],
        "reminders": [
            {
                "id": r.id,
                "conversation_id": r.conversation_id,
                "status": r.status,
                "scheduled_for": r.scheduled_for.isoformat(),
                "sent_at": r.sent_at.isoformat() if r.sent_at else None,
                "skip_reason": r.skip_reason,
            }
            for r in reminders
        ],
    }


@router.get("/audit-logs")
def list_audit_logs(limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return {
        "items": [
            {
                "id": l.id,
                "actor": l.actor,
                "entity_type": l.entity_type,
                "entity_id": l.entity_id,
                "action": l.action,
                "detail": json.loads(l.detail_json) if l.detail_json else None,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ]
    }
