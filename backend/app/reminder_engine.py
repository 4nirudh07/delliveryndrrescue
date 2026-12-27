from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List
from sqlalchemy.orm import Session
from .audit import add_audit_log, add_timeline_event
from .brand_policy import get_brand_policy
from .config import get_settings
from .models import Conversation, Message, ReminderJob, Shipment
from .state_machine import NO_REMINDER_STATES, ConversationState, ResolutionOutcome
from .templates import reminder_msg
from .voice_service import trigger_voice_fallback


def schedule_single_reminder(db: Session, conv: Conversation) -> ReminderJob | None:
    """
    Persist exactly ONE reminder job per conversation.
    Never creates a second reminder or schedules for terminal / opted-out / escalated states.
    """
    if conv.opted_out or conv.human_takeover or conv.reminder_count >= 1:
        return None
    if ConversationState(conv.state) in NO_REMINDER_STATES:
        return None

    existing = db.query(ReminderJob).filter(ReminderJob.conversation_id == conv.id).first()
    if existing:
        return existing

    settings = get_settings()
    due = datetime.now(timezone.utc) + timedelta(minutes=settings.reminder_delay_minutes)
    job = ReminderJob(
        conversation_id=conv.id,
        awb=conv.awb,
        scheduled_for=due,
        status="SCHEDULED",
    )
    db.add(job)
    return job


def cancel_pending_reminder(db: Session, conversation_id: str, reason: str) -> None:
    job = (
        db.query(ReminderJob)
        .filter(ReminderJob.conversation_id == conversation_id, ReminderJob.status == "SCHEDULED")
        .first()
    )
    if job:
        job.status = "CANCELLED"
        job.skip_reason = reason


def process_due_reminders(db: Session, now: datetime | None = None, force_conversation_id: str | None = None) -> Dict[str, Any]:
    """
    Persistent DB-backed reminder processor.
    Rules enforced deterministically:
    - Send at most ONE reminder per conversation.
    - Never send after STOP / opt-out, resolution, refusal, closure, or human takeover.
    - If a reminder was already sent and the customer still hasn't replied, escalate to ops.
    """
    current_time = now or datetime.now(timezone.utc)
    q = db.query(ReminderJob).filter(ReminderJob.status == "SCHEDULED")
    if force_conversation_id:
        q = q.filter(ReminderJob.conversation_id == force_conversation_id)
    else:
        q = q.filter(ReminderJob.scheduled_for <= current_time)

    jobs: List[ReminderJob] = q.all()
    sent = 0
    skipped = 0
    escalated = 0

    for job in jobs:
        conv = db.query(Conversation).filter(Conversation.id == job.conversation_id).first()
        if not conv:
            job.status = "SKIPPED"
            job.skip_reason = "Conversation not found"
            skipped += 1
            continue

        if conv.opted_out or conv.human_takeover or conv.reminder_count >= 1 or ConversationState(conv.state) in NO_REMINDER_STATES:
            job.status = "SKIPPED"
            job.skip_reason = (
                "opted_out" if conv.opted_out
                else "human_takeover" if conv.human_takeover
                else "already_sent" if conv.reminder_count >= 1
                else f"state_{conv.state}"
            )
            skipped += 1
            continue

        text = reminder_msg(conv.detected_language or "en", conv.awb)
        msg = Message(
            conversation_id=conv.id,
            sender="agent",
            text=text,
            language=conv.detected_language,
            intent="reminder",
        )
        db.add(msg)
        conv.reminder_count += 1
        conv.cost_inr = round((conv.cost_inr or 0.0) + get_settings().estimated_cost_per_msg_inr, 2)
        conv.last_activity_at = current_time

        job.status = "SENT"
        job.sent_at = current_time
        sent += 1

        add_timeline_event(
            db,
            awb=conv.awb,
            conversation_id=conv.id,
            event_type="REMINDER_SENT",
            action_performed="Single follow-up reminder sent to customer",
            action_status="INFO",
        )
        add_audit_log(
            db,
            actor="reminder_engine",
            entity_type="conversation",
            entity_id=conv.id,
            action="REMINDER_SENT",
            detail={"awb": conv.awb},
        )

    # Escalate conversations that already received their 1 reminder and still have no customer reply
    if not force_conversation_id:
        stale_jobs = (
            db.query(ReminderJob)
            .filter(
                ReminderJob.status == "SENT",
                ReminderJob.sent_at <= current_time - timedelta(minutes=get_settings().reminder_delay_minutes),
            )
            .all()
        )
        for sj in stale_jobs:
            conv = db.query(Conversation).filter(Conversation.id == sj.conversation_id).first()
            if (
                conv
                and conv.turn_count == 0
                and not conv.opted_out
                and not conv.human_takeover
                and conv.state in {ConversationState.CONTACTED.value, ConversationState.AWAITING_CUSTOMER.value}
            ):
                conv.state = ConversationState.ESCALATED.value
                conv.outcome = ResolutionOutcome.CUSTOMER_UNREACHABLE.value
                conv.resolved_at = current_time
                add_timeline_event(
                    db,
                    awb=conv.awb,
                    conversation_id=conv.id,
                    event_type="ESCALATED_NO_REPLY",
                    action_performed="No reply after single reminder; escalated to operations desk",
                    action_status="ESCALATED",
                )
                # Trigger outbound voice fallback (simulated unless Twilio creds are set)
                ship = db.query(Shipment).filter(Shipment.awb == conv.awb).first()
                policy = get_brand_policy(db, ship.brand if ship else None)
                if get_settings().enable_voice_fallback and policy["voice_fallback_enabled"]:
                    trigger_voice_fallback(db, conv, actor="reminder_engine")
                escalated += 1

    db.commit()
    return {"sent": sent, "skipped": skipped, "escalated": escalated}
