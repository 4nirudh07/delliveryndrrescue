import json
from typing import Any, Optional
from sqlalchemy.orm import Session
from .models import AuditLog, TimelineEvent
from .pii import scrub_dict_for_logs


def add_timeline_event(
    db: Session,
    *,
    awb: str,
    event_type: str,
    action_performed: str,
    action_status: str = "INFO",
    conversation_id: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
) -> TimelineEvent:
    safe_meta = scrub_dict_for_logs(metadata) if metadata else None
    ev = TimelineEvent(
        awb=awb,
        conversation_id=conversation_id,
        event_type=event_type,
        action_performed=action_performed,
        action_status=action_status,
        metadata_json=json.dumps(safe_meta, ensure_ascii=False) if safe_meta is not None else None,
    )
    db.add(ev)
    return ev


def add_audit_log(
    db: Session,
    *,
    actor: str,
    entity_type: str,
    entity_id: str,
    action: str,
    detail: Optional[dict[str, Any]] = None,
) -> AuditLog:
    safe_detail = scrub_dict_for_logs(detail) if detail else None
    log = AuditLog(
        actor=actor,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        detail_json=json.dumps(safe_detail, ensure_ascii=False) if safe_detail is not None else None,
    )
    db.add(log)
    return log
