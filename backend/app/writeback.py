import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from .audit import add_audit_log, add_timeline_event
from .logging_utils import get_logger, log_event
from .models import Conversation, Shipment, WriteIntent
from .tms_client import (
    TmsClient,
    TmsError,
    TmsUncertainWriteError,
    TmsValidationError,
)

logger = get_logger("writeback")


@dataclass
class WriteBackResult:
    status: str  # CONFIRMED | UNCERTAIN | FAILED
    idempotency_key: str
    tms_response: Optional[Dict[str, Any]] = None
    reconciled: bool = False
    error: Optional[str] = None
    duplicate_prevented: bool = False


def make_idempotency_key(awb: str, action_type: str, payload: Dict[str, Any]) -> str:
    """
    Deterministic operation identifier so identical write intents across retries
    or server restarts always reuse the exact same TMS Idempotency-Key.
    """
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    digest = hashlib.sha256(f"{awb}:{action_type}:{canonical}".encode("utf-8")).hexdigest()[:24]
    return f"dlv-{action_type}-{awb}-{digest}"


def _verify_shipment_state(action_type: str, payload: Dict[str, Any], shipment_state: Dict[str, Any]) -> bool:
    """Check whether GET /v1/shipments/{awb} already reflects the intended write."""
    timeline = shipment_state.get("timeline") or []
    events = {str(t.get("event", "")).upper() for t in timeline if isinstance(t, dict)}

    if action_type == "reattempt":
        nxt = shipment_state.get("next_attempt") or {}
        if (
            nxt.get("date") == payload.get("date")
            and nxt.get("slot") == payload.get("slot")
        ):
            return True
        for t in timeline:
            if isinstance(t, dict) and str(t.get("event", "")).upper() == "REATTEMPT_SCHEDULED":
                detail = str(t.get("detail", ""))
                if payload.get("date", "") in detail and payload.get("slot", "") in detail:
                    return True
        return False

    if action_type == "address":
        addr = shipment_state.get("address") or {}
        if (
            str(addr.get("pincode", "")).strip() == str(payload.get("pincode", "")).strip()
            and str(addr.get("line1", "")).strip().lower() == str(payload.get("line1", "")).strip().lower()
        ):
            return True
        return False

    if action_type == "payment_mode":
        mode = str(shipment_state.get("payment_mode", "")).upper()
        return mode in {"PREPAID", "PREPAID_PENDING"} or "PAYMENT_MODE_UPDATED" in events

    if action_type == "rto":
        return str(shipment_state.get("status", "")).upper() == "RTO_CONFIRMED" or "RTO_CONFIRMED" in events

    if action_type == "opt_out":
        return bool(shipment_state.get("opted_out")) is True or "OPTED_OUT" in events

    return False


def _dispatch_tms_write(tms: TmsClient, awb: str, action_type: str, payload: Dict[str, Any], idempotency_key: str) -> Dict[str, Any]:
    if action_type == "reattempt":
        return tms.schedule_reattempt(
            awb=awb,
            date=payload["date"],
            slot=payload["slot"],
            note=payload.get("note", "Scheduled via NDR Rescue Agent"),
            idempotency_key=idempotency_key,
        )
    if action_type == "address":
        return tms.update_address(
            awb=awb,
            line1=payload["line1"],
            landmark=payload["landmark"],
            city=payload["city"],
            pincode=payload["pincode"],
            idempotency_key=idempotency_key,
        )
    if action_type == "payment_mode":
        return tms.switch_to_prepaid(awb=awb, idempotency_key=idempotency_key)
    if action_type == "rto":
        return tms.mark_rto(awb=awb, reason=payload.get("reason", "Customer declined delivery"), idempotency_key=idempotency_key)
    if action_type == "opt_out":
        return tms.mark_opt_out(awb=awb, idempotency_key=idempotency_key)
    raise ValueError(f"Unsupported TMS write action_type: {action_type}")


def _sync_local_shipment(db: Session, awb: str, action_type: str, payload: Dict[str, Any], tms_data: Optional[Dict[str, Any]]) -> None:
    ship = db.query(Shipment).filter(Shipment.awb == awb).first()
    if not ship:
        return
    if tms_data:
        if tms_data.get("status"):
            ship.status = tms_data["status"]
        if tms_data.get("payment_mode"):
            ship.payment_mode = tms_data["payment_mode"]
        if tms_data.get("payment_link"):
            ship.payment_link = tms_data["payment_link"]
        if tms_data.get("opted_out") is not None:
            ship.opted_out = bool(tms_data["opted_out"])
        if isinstance(tms_data.get("address"), dict):
            addr = tms_data["address"]
            ship.address_line1 = addr.get("line1") or ship.address_line1
            ship.address_landmark = addr.get("landmark") or ship.address_landmark
            ship.address_city = addr.get("city") or ship.address_city
            ship.address_pincode = addr.get("pincode") or ship.address_pincode
        if isinstance(tms_data.get("next_attempt"), dict):
            ship.next_attempt_date = tms_data["next_attempt"].get("date")
            ship.next_attempt_slot = tms_data["next_attempt"].get("slot")

    if action_type == "reattempt":
        ship.is_rescued = True
        ship.next_attempt_date = payload.get("date") or ship.next_attempt_date
        ship.next_attempt_slot = payload.get("slot") or ship.next_attempt_slot
        if ship.status == "NDR":
            ship.status = "REATTEMPT_SCHEDULED"
    elif action_type == "address":
        ship.is_rescued = True
        ship.address_line1 = payload.get("line1") or ship.address_line1
        ship.address_landmark = payload.get("landmark") or ship.address_landmark
        ship.address_city = payload.get("city") or ship.address_city
        ship.address_pincode = payload.get("pincode") or ship.address_pincode
    elif action_type == "payment_mode":
        ship.is_rescued = True
        if ship.payment_mode == "COD":
            ship.payment_mode = "PREPAID_PENDING"
    elif action_type == "rto":
        ship.status = "RTO_CONFIRMED"
        ship.is_rescued = False
    elif action_type == "opt_out":
        ship.opted_out = True


def reconcile_intent(db: Session, tms: TmsClient, intent: WriteIntent) -> WriteBackResult:
    """
    Query GET /v1/shipments/{awb} to determine whether an UNCERTAIN or PENDING write
    already landed on the TMS before ever attempting a retry.
    """
    payload = json.loads(intent.payload_json)
    try:
        shipment_state = tms.get_shipment(intent.awb)
    except TmsError as exc:
        log_event(logger, "WARNING", "Reconciliation GET failed", awb=intent.awb, idem=intent.idempotency_key, error=str(exc))
        intent.status = "UNCERTAIN"
        intent.last_error = f"Reconciliation failed: {exc}"
        db.commit()
        return WriteBackResult(
            status="UNCERTAIN",
            idempotency_key=intent.idempotency_key,
            error=intent.last_error,
        )

    if _verify_shipment_state(intent.action_type, payload, shipment_state):
        intent.status = "CONFIRMED"
        intent.reconciled = True
        intent.confirmed_at = datetime.now(timezone.utc)
        intent.tms_response_json = json.dumps(shipment_state, ensure_ascii=False)
        _sync_local_shipment(db, intent.awb, intent.action_type, payload, shipment_state)
        add_timeline_event(
            db,
            awb=intent.awb,
            conversation_id=intent.conversation_id,
            event_type="TMS_WRITE_RECONCILED",
            action_performed=f"Verified {intent.action_type} landed on TMS after uncertain response",
            action_status="CONFIRMED",
            metadata={"idempotency_key": intent.idempotency_key},
        )
        add_audit_log(
            db,
            actor="writeback_reconciler",
            entity_type="write_intent",
            entity_id=intent.idempotency_key,
            action="RECONCILED_CONFIRMED",
            detail={"awb": intent.awb, "action_type": intent.action_type},
        )
        db.commit()
        return WriteBackResult(
            status="CONFIRMED",
            idempotency_key=intent.idempotency_key,
            tms_response=shipment_state,
            reconciled=True,
        )

    # Definitely NOT applied on TMS yet; safe to retry once using the SAME Idempotency-Key
    log_event(logger, "INFO", "Reconciliation shows write not yet applied; retrying with same key", awb=intent.awb, idem=intent.idempotency_key)
    try:
        intent.attempts += 1
        tms_resp = _dispatch_tms_write(tms, intent.awb, intent.action_type, payload, intent.idempotency_key)
    except TmsValidationError as exc:
        intent.status = "FAILED"
        intent.last_http_status = exc.status_code
        intent.last_error = str(exc)
        db.commit()
        return WriteBackResult(status="FAILED", idempotency_key=intent.idempotency_key, error=str(exc))
    except TmsUncertainWriteError as exc:
        # Second uncertain attempt — verify one last time before giving up
        intent.last_http_status = exc.status_code
        intent.last_error = str(exc)
        try:
            state2 = tms.get_shipment(intent.awb)
            if _verify_shipment_state(intent.action_type, payload, state2):
                intent.status = "CONFIRMED"
                intent.reconciled = True
                intent.confirmed_at = datetime.now(timezone.utc)
                intent.tms_response_json = json.dumps(state2, ensure_ascii=False)
                _sync_local_shipment(db, intent.awb, intent.action_type, payload, state2)
                db.commit()
                return WriteBackResult(
                    status="CONFIRMED",
                    idempotency_key=intent.idempotency_key,
                    tms_response=state2,
                    reconciled=True,
                )
        except TmsError:
            pass
        intent.status = "UNCERTAIN"
        db.commit()
        return WriteBackResult(status="UNCERTAIN", idempotency_key=intent.idempotency_key, error=str(exc))
    except TmsError as exc:
        intent.status = "UNCERTAIN"
        intent.last_http_status = exc.status_code
        intent.last_error = str(exc)
        db.commit()
        return WriteBackResult(status="UNCERTAIN", idempotency_key=intent.idempotency_key, error=str(exc))

    intent.status = "CONFIRMED"
    intent.reconciled = True
    intent.confirmed_at = datetime.now(timezone.utc)
    intent.tms_response_json = json.dumps(tms_resp, ensure_ascii=False)
    _sync_local_shipment(db, intent.awb, intent.action_type, payload, tms_resp)
    add_timeline_event(
        db,
        awb=intent.awb,
        conversation_id=intent.conversation_id,
        event_type="TMS_WRITE_VERIFIED",
        action_performed=f"TMS {intent.action_type} succeeded after reconciliation retry",
        action_status="CONFIRMED",
        metadata={"idempotency_key": intent.idempotency_key},
    )
    db.commit()
    return WriteBackResult(
        status="CONFIRMED",
        idempotency_key=intent.idempotency_key,
        tms_response=tms_resp,
        reconciled=True,
    )


def execute_idempotent_write(
    db: Session,
    tms: TmsClient,
    *,
    awb: str,
    conversation: Optional[Conversation],
    action_type: str,
    payload: Dict[str, Any],
) -> WriteBackResult:
    """
    Guarantees safe, idempotent TMS write-back:
    1. Compute deterministic Idempotency-Key.
    2. If an identical WriteIntent is already CONFIRMED, return immediately without re-sending (duplicate prevented).
    3. If an identical WriteIntent is UNCERTAIN/PENDING, reconcile via GET /v1/shipments/{awb} before retrying.
    4. Persist WriteIntent=PENDING BEFORE sending HTTP request.
    5. On lost response / timeout / 5xx, mark UNCERTAIN and reconcile immediately.
    """
    idem_key = make_idempotency_key(awb, action_type, payload)
    existing = db.query(WriteIntent).filter(WriteIntent.idempotency_key == idem_key).first()

    if existing:
        if existing.status == "CONFIRMED":
            log_event(logger, "INFO", "Duplicate write prevented", awb=awb, action_type=action_type, idem=idem_key)
            cached = json.loads(existing.tms_response_json) if existing.tms_response_json else None
            return WriteBackResult(
                status="CONFIRMED",
                idempotency_key=idem_key,
                tms_response=cached,
                duplicate_prevented=True,
            )
        if existing.status in {"UNCERTAIN", "PENDING"}:
            return reconcile_intent(db, tms, existing)
        # FAILED previously — reset for explicit retry with same idempotency key
        existing.status = "PENDING"
        existing.last_error = None
        intent = existing
    else:
        intent = WriteIntent(
            idempotency_key=idem_key,
            conversation_id=conversation.id if conversation else None,
            awb=awb,
            action_type=action_type,
            payload_json=json.dumps(payload, ensure_ascii=False),
            status="PENDING",
            attempts=0,
        )
        db.add(intent)
        add_timeline_event(
            db,
            awb=awb,
            conversation_id=conversation.id if conversation else None,
            event_type="TMS_WRITE_INITIATED",
            action_performed=f"TMS {action_type} write initiated",
            action_status="PENDING",
            metadata={"idempotency_key": idem_key},
        )
        db.commit()
        db.refresh(intent)

    try:
        intent.attempts += 1
        db.commit()
        tms_resp = _dispatch_tms_write(tms, awb, action_type, payload, idem_key)
    except TmsUncertainWriteError as exc:
        intent.status = "UNCERTAIN"
        intent.last_http_status = exc.status_code
        intent.last_error = str(exc)
        add_timeline_event(
            db,
            awb=awb,
            conversation_id=conversation.id if conversation else None,
            event_type="TMS_WRITE_UNCERTAIN",
            action_performed=f"TMS {action_type} response lost/5xx — reconciling against TMS",
            action_status="UNCERTAIN",
            metadata={"idempotency_key": idem_key, "error": str(exc)},
        )
        db.commit()
        return reconcile_intent(db, tms, intent)
    except TmsValidationError as exc:
        intent.status = "FAILED"
        intent.last_http_status = exc.status_code
        intent.last_error = str(exc)
        add_timeline_event(
            db,
            awb=awb,
            conversation_id=conversation.id if conversation else None,
            event_type="TMS_WRITE_REJECTED",
            action_performed=f"TMS rejected {action_type}: {exc}",
            action_status="FAILED",
            metadata={"idempotency_key": idem_key, "status_code": exc.status_code},
        )
        add_audit_log(
            db,
            actor="writeback",
            entity_type="write_intent",
            entity_id=idem_key,
            action="WRITE_REJECTED",
            detail={"awb": awb, "action_type": action_type, "status": exc.status_code},
        )
        db.commit()
        return WriteBackResult(status="FAILED", idempotency_key=idem_key, error=str(exc))
    except TmsError as exc:
        intent.status = "UNCERTAIN"
        intent.last_http_status = exc.status_code
        intent.last_error = str(exc)
        db.commit()
        return reconcile_intent(db, tms, intent)

    intent.status = "CONFIRMED"
    intent.confirmed_at = datetime.now(timezone.utc)
    intent.tms_response_json = json.dumps(tms_resp, ensure_ascii=False)
    _sync_local_shipment(db, awb, action_type, payload, tms_resp)
    add_timeline_event(
        db,
        awb=awb,
        conversation_id=conversation.id if conversation else None,
        event_type="TMS_WRITE_VERIFIED",
        action_performed=f"TMS {action_type} verified",
        action_status="CONFIRMED",
        metadata={"idempotency_key": idem_key},
    )
    add_audit_log(
        db,
        actor="writeback",
        entity_type="write_intent",
        entity_id=idem_key,
        action="WRITE_CONFIRMED",
        detail={"awb": awb, "action_type": action_type},
    )
    db.commit()
    return WriteBackResult(
        status="CONFIRMED",
        idempotency_key=idem_key,
        tms_response=tms_resp,
    )
