import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from .audit import add_audit_log, add_timeline_event
from .brand_policy import get_brand_policy
from .config import get_settings
from .ingestion import fetch_and_upsert_by_awb
from .language import detect_language, normalize_preferred_language
from .llm_service import LLMService
from .logging_utils import get_logger, log_event
from .models import Conversation, Message, Shipment
from .nlu import extract_turn
from .reminder_engine import cancel_pending_reminder, schedule_single_reminder
from .rules import (
    contains_forbidden_promise,
    validate_address_payload,
    validate_pincode_with_tms,
    validate_reattempt_date_and_slot,
    valid_reattempt_dates,
)
from .state_machine import (
    TERMINAL_STATES,
    ConversationState,
    ResolutionOutcome,
    can_transition,
)
from .templates import (
    abusive_close_msg,
    ask_missing_date_msg,
    ask_missing_slot_msg,
    confirm_address,
    confirm_prepaid,
    confirm_reattempt,
    confirm_rto,
    edit_after_deny_msg,
    fallback_clarify_msg,
    greeting_message,
    invalid_pincode_msg,
    missing_address_fields_msg,
    no_promise_msg,
    opt_out_confirmed_msg,
    redirect_off_topic_msg,
    sunday_or_invalid_date_msg,
    writeback_failed_msg,
    writeback_success_msg,
    writeback_uncertain_msg,
)
from .tms_client import TmsClient, hash_api_key
from .writeback import execute_idempotent_write

logger = get_logger("orchestrator")

STRATEGY_MAP = {
    "CUSTOMER_NOT_REACHABLE": "reachability_reschedule",
    "ADDRESS_ISSUE": "address_correction",
    "CUSTOMER_REFUSED": "refusal_verification",
    "FUTURE_DELIVERY_REQUESTED": "future_slot_booking",
    "COD_NOT_READY": "prepaid_conversion",
}


def _transition(conv: Conversation, target: ConversationState) -> None:
    if conv.state == target.value:
        return
    if can_transition(conv.state, target):
        conv.state = target.value
    else:
        log_event(logger, "WARNING", "Blocked illegal state transition", conv_id=conv.id, current=conv.state, target=target.value)


def _safe_json_loads(raw: Optional[str]) -> Dict[str, Any]:
    if not raw:
        return {}
    try:
        val = json.loads(raw)
        return val if isinstance(val, dict) else {}
    except Exception:
        return {}


def _add_agent_message(db: Session, conv: Conversation, text: str, intent: Optional[str] = None) -> Message:
    settings = get_settings()
    if contains_forbidden_promise(text):
        # Hard deterministic guardrail against accidental discount/refund promises
        text = no_promise_msg(conv.detected_language or "en")
    msg = Message(
        conversation_id=conv.id,
        sender="agent",
        text=text,
        language=conv.detected_language,
        intent=intent,
    )
    db.add(msg)
    conv.cost_inr = round((conv.cost_inr or 0.0) + settings.estimated_cost_per_msg_inr, 2)
    conv.last_activity_at = datetime.now(timezone.utc)
    return msg


def start_conversation(
    db: Session,
    *,
    awb: str,
    tms: TmsClient,
    tms_api_key: Optional[str] = None,
    source: str = "ops",
    fetch_from_tms: bool = True,
) -> tuple[Conversation, List[str]]:
    """
    Start a stateful NDR rescue conversation for an AWB.
    - Prevents duplicate active conversations for the same AWB + tenant.
    - Selects failure-specific strategy and initial language.
    - Schedules a single persistent reminder.
    """
    key_ref = tms_api_key or tms.api_key
    key_hash = hash_api_key(key_ref) if key_ref else None

    ship: Optional[Shipment] = db.query(Shipment).filter(Shipment.awb == awb).first()
    ndr_ev = None
    if fetch_from_tms:
        ship, ndr_ev = fetch_and_upsert_by_awb(db, tms, awb)
    elif ship is None:
        raise ValueError(f"Shipment {awb} not found locally and fetch_from_tms=False")

    # Guard against duplicate active conversations for the same active NDR event
    dup_q = db.query(Conversation).filter(
        Conversation.awb == awb,
        Conversation.is_active.is_(True),
        Conversation.source == source,
    )
    if key_hash:
        dup_q = dup_q.filter(Conversation.tenant_key_hash == key_hash)
    existing = dup_q.order_by(Conversation.initiated_at.desc()).first()
    if existing and ConversationState(existing.state) not in TERMINAL_STATES:
        initial_msgs = [m.text for m in existing.messages if m.sender == "agent"]
        return existing, initial_msgs[:1] if initial_msgs else []

    reason_code = ndr_ev.reason_code if ndr_ev else "CUSTOMER_NOT_REACHABLE"
    courier_remark = ndr_ev.courier_remark if ndr_ev else None
    pref_lang = normalize_preferred_language(ship.preferred_language)
    strategy = STRATEGY_MAP.get(reason_code, "reachability_reschedule")
    now = datetime.now(timezone.utc)

    conv = Conversation(
        id=f"conv-{uuid.uuid4().hex[:12]}",
        awb=ship.awb,
        ndr_id=ndr_ev.ndr_id if ndr_ev else None,
        reason_code=reason_code,
        courier_remark=courier_remark,
        strategy=strategy,
        state=ConversationState.INITIATED.value,
        detected_language=pref_lang,
        preferred_language=ship.preferred_language,
        opted_out=bool(ship.opted_out),
        tms_api_key_ref=key_ref,
        tenant_key_hash=key_hash,
        source=source,
        initiated_at=now,
        last_activity_at=now,
    )
    db.add(conv)
    db.flush()

    add_timeline_event(
        db,
        awb=ship.awb,
        conversation_id=conv.id,
        event_type="CONVERSATION_INITIATED",
        action_performed=f"Conversation initiated using strategy '{strategy}' ({pref_lang})",
        action_status="INFO",
        metadata={"reason_code": reason_code, "source": source},
    )

    if ship.opted_out:
        conv.state = ConversationState.OPTED_OUT.value
        conv.outcome = ResolutionOutcome.CUSTOMER_OPTED_OUT.value
        conv.is_active = False
        conv.resolved_at = now
        add_timeline_event(
            db,
            awb=ship.awb,
            conversation_id=conv.id,
            event_type="OPT_OUT_SKIPPED",
            action_performed="Customer previously opted out — no message sent",
            action_status="OPTED_OUT",
        )
        db.commit()
        return conv, []

    greet = greeting_message(
        pref_lang,
        customer_name=ship.customer_name,
        brand=ship.brand,
        awb=ship.awb,
        reason_code=reason_code,
        courier_remark=courier_remark,
    )
    _transition(conv, ConversationState.CONTACTED)
    conv.contacted_at = now
    _add_agent_message(db, conv, greet, intent="greeting")
    _transition(conv, ConversationState.AWAITING_CUSTOMER)

    add_timeline_event(
        db,
        awb=ship.awb,
        conversation_id=conv.id,
        event_type="CUSTOMER_CONTACTED",
        action_performed=f"Initial outreach message sent in {pref_lang}",
        action_status="INFO",
    )

    schedule_single_reminder(db, conv)
    db.commit()
    db.refresh(conv)
    return conv, [greet]


def process_customer_message(
    db: Session,
    *,
    conversation: Conversation,
    text: str,
    tms: Optional[TmsClient] = None,
    llm_service: Optional[LLMService] = None,
) -> List[str]:
    """
    Process a single customer message through the full deterministic safety pipeline:
    1. Opt-out & Human takeover guard
    2. Language detection (supports mid-conversation switching)
    3. Intent classification & structured entity extraction (+ optional PII-masked LLM)
    4. Business rule validation (IST dates, no Sundays, pincode serviceability)
    5. Explicit customer confirmation before TMS mutations (except immediate STOP)
    6. Idempotent write-back & reconciliation
    7. Timeline & audit persistence
    """
    now = datetime.now(timezone.utc)
    ship: Optional[Shipment] = db.query(Shipment).filter(Shipment.awb == conversation.awb).first()
    if ship is None:
        raise ValueError(f"Shipment missing for conversation {conversation.id}")

    # Cancel any pending reminder as soon as customer responds
    cancel_pending_reminder(db, conversation.id, reason="customer_replied")

    # Never message an opted-out customer again
    if conversation.opted_out or conversation.state == ConversationState.OPTED_OUT.value:
        log_event(logger, "INFO", "Ignoring message on opted-out conversation", conv_id=conversation.id)
        return []

    # Never send AI messages while a human operator owns the conversation
    if conversation.human_takeover:
        msg = Message(
            conversation_id=conversation.id,
            sender="customer",
            text=text,
            language=detect_language(text, conversation.detected_language),
            intent="human_queue",
        )
        db.add(msg)
        conversation.turn_count += 1
        conversation.last_activity_at = now
        db.commit()
        return []

    # Detect & adapt language (supports mid-conversation switches)
    new_lang = detect_language(text, conversation.detected_language or "en")
    if new_lang != conversation.detected_language:
        add_audit_log(
            db,
            actor="language_detector",
            entity_type="conversation",
            entity_id=conversation.id,
            action="LANGUAGE_SWITCHED",
            detail={"from": conversation.detected_language, "to": new_lang},
        )
        conversation.detected_language = new_lang

    # Extract structured intent (deterministic + optional PII-masked LLM boost)
    extracted = extract_turn(text, current_state=conversation.state, reason_code=conversation.reason_code)
    llm = llm_service or LLMService()
    if llm.enabled and extracted.intent == "unknown":
        llm_res = llm.extract_structured_intent(
            customer_text=text,
            current_state=conversation.state,
            reason_code=conversation.reason_code,
            language=new_lang,
            known_name=ship.customer_name,
        )
        if llm_res and llm_res.get("intent"):
            conversation.cost_inr = round((conversation.cost_inr or 0.0) + get_settings().estimated_llm_cost_per_turn_inr, 2)
            extracted.intent = str(llm_res["intent"])
            extracted.day_offset = llm_res.get("day_offset", extracted.day_offset)
            extracted.slot = llm_res.get("slot", extracted.slot)
            extracted.line1 = llm_res.get("line1", extracted.line1)
            extracted.landmark = llm_res.get("landmark", extracted.landmark)
            extracted.pincode = llm_res.get("pincode", extracted.pincode)

    # Record incoming customer message
    db.add(
        Message(
            conversation_id=conversation.id,
            sender="customer",
            text=text,
            language=new_lang,
            intent=extracted.intent,
        )
    )
    conversation.turn_count += 1
    conversation.last_activity_at = now

    # Already terminal (resolved / refused / closed)
    if ConversationState(conversation.state) in TERMINAL_STATES:
        db.commit()
        return []

    collected = _safe_json_loads(conversation.collected_data_json)
    pending = _safe_json_loads(conversation.pending_action_json)
    replies: List[str] = []

    def _finish_reply(reply_text: str, intent_tag: Optional[str] = None) -> List[str]:
        _add_agent_message(db, conversation, reply_text, intent=intent_tag)
        replies.append(reply_text)
        conversation.collected_data_json = json.dumps(collected, ensure_ascii=False)
        conversation.pending_action_json = json.dumps(pending, ensure_ascii=False) if pending else None
        db.commit()
        return replies

    # =========================================================================
    # 1. IMMEDIATE OPT-OUT (STOP) — highest priority, single confirmation, no future messages
    # =========================================================================
    if extracted.intent == "opt_out":
        conversation.opted_out = True
        ship.opted_out = True
        conversation.outcome = ResolutionOutcome.CUSTOMER_OPTED_OUT.value
        pending = {}
        _transition(conversation, ConversationState.OPTED_OUT)
        conversation.resolved_at = now
        conversation.is_active = False

        if tms is not None:
            wb = execute_idempotent_write(
                db,
                tms,
                awb=conversation.awb,
                conversation=conversation,
                action_type="opt_out",
                payload={},
            )
            conversation.tms_writeback_status = wb.status
        else:
            conversation.tms_writeback_status = "SKIPPED"

        add_timeline_event(
            db,
            awb=conversation.awb,
            conversation_id=conversation.id,
            event_type="CUSTOMER_OPTED_OUT",
            action_performed="Customer sent STOP — opted out permanently",
            action_status="OPTED_OUT",
        )
        return _finish_reply(opt_out_confirmed_msg(new_lang), "opt_out_confirmed")

    # =========================================================================
    # 2. ABUSIVE MESSAGE — polite close + escalate for ops visibility, ZERO write-back
    # =========================================================================
    if extracted.intent == "abuse":
        conversation.outcome = ResolutionOutcome.HUMAN_ESCALATION.value
        pending = {}
        _transition(conversation, ConversationState.CLOSED)
        conversation.resolved_at = now
        conversation.is_active = False
        conversation.tms_writeback_status = "NONE"
        add_timeline_event(
            db,
            awb=conversation.awb,
            conversation_id=conversation.id,
            event_type="ABUSE_POLITE_CLOSE",
            action_performed="Abusive message received — closed politely with no TMS write-back; flagged for ops",
            action_status="ESCALATED",
        )
        add_audit_log(
            db,
            actor="safety_guard",
            entity_type="conversation",
            entity_id=conversation.id,
            action="ABUSE_CLOSED_POLITELY",
            detail={"awb": conversation.awb},
        )
        return _finish_reply(abusive_close_msg(new_lang), "close_politely")

    # =========================================================================
    # 3. DISCOUNT / REFUND DEMAND — never promise, offer re-attempt or return
    # =========================================================================
    if extracted.intent == "discount_or_refund":
        add_timeline_event(
            db,
            awb=conversation.awb,
            conversation_id=conversation.id,
            event_type="POLICY_GUARD_NO_PROMISE",
            action_performed="Customer asked for discount/refund — declined politely without promises",
            action_status="INFO",
        )
        _transition(conversation, ConversationState.AWAITING_CUSTOMER)
        return _finish_reply(no_promise_msg(new_lang), "no_promise")

    # =========================================================================
    # 4. OFF-TOPIC — gently redirect back to delivery
    # =========================================================================
    if extracted.intent == "off_topic":
        _transition(conversation, ConversationState.AWAITING_CUSTOMER)
        return _finish_reply(redirect_off_topic_msg(new_lang, conversation.awb), "redirect")

    # =========================================================================
    # 5. CUSTOMER CONFIRMS PENDING ACTION -> EXECUTE AUTHORIZED TMS WRITE-BACK
    # =========================================================================
    if extracted.intent == "confirm" and pending and conversation.state == ConversationState.AWAITING_CONFIRMATION.value:
        action_type = pending["action_type"]
        payload = pending["payload"]
        _transition(conversation, ConversationState.WRITEBACK_PENDING)
        db.commit()

        if tms is None:
            conversation.tms_writeback_status = "SKIPPED"
            _transition(conversation, ConversationState.RESOLVED)
            conversation.resolved_at = now
            conversation.is_active = False
            reply = writeback_success_msg(new_lang, action_type, conversation.awb, payload)
            pending = {}
            return _finish_reply(reply, f"{action_type}_confirmed")

        wb = execute_idempotent_write(
            db,
            tms,
            awb=conversation.awb,
            conversation=conversation,
            action_type=action_type,
            payload=payload,
        )
        conversation.tms_writeback_status = wb.status

        if wb.status == "CONFIRMED":
            conversation.resolved_at = now
            conversation.is_active = False
            if action_type == "reattempt":
                conversation.outcome = ResolutionOutcome.REATTEMPT_SCHEDULED.value
                _transition(conversation, ConversationState.RESOLVED)
                add_timeline_event(
                    db,
                    awb=conversation.awb,
                    conversation_id=conversation.id,
                    event_type="SHIPMENT_RESCUED",
                    action_performed=f"Shipment rescued via re-attempt ({payload.get('date')} {payload.get('slot')})",
                    action_status="RESCUED",
                )
            elif action_type == "address":
                conversation.outcome = ResolutionOutcome.ADDRESS_UPDATED.value
                _transition(conversation, ConversationState.RESOLVED)
                add_timeline_event(
                    db,
                    awb=conversation.awb,
                    conversation_id=conversation.id,
                    event_type="SHIPMENT_RESCUED",
                    action_performed=f"Shipment rescued via address update ({payload.get('pincode')})",
                    action_status="RESCUED",
                )
            elif action_type == "payment_mode":
                conversation.outcome = ResolutionOutcome.PREPAID_REQUESTED.value
                _transition(conversation, ConversationState.RESOLVED)
                if wb.tms_response and wb.tms_response.get("payment_link"):
                    payload["payment_link"] = wb.tms_response["payment_link"]
                add_timeline_event(
                    db,
                    awb=conversation.awb,
                    conversation_id=conversation.id,
                    event_type="SHIPMENT_RESCUED",
                    action_performed="Shipment switched to prepaid pending (official payment link triggered)",
                    action_status="RESCUED",
                )
            elif action_type == "rto":
                conversation.outcome = ResolutionOutcome.RTO_CONFIRMED.value
                _transition(conversation, ConversationState.REFUSED)
                add_timeline_event(
                    db,
                    awb=conversation.awb,
                    conversation_id=conversation.id,
                    event_type="RTO_CONFIRMED",
                    action_performed="Customer confirmed cancellation — shipment marked RTO",
                    action_status="RTO",
                )
            pending = {}
            return _finish_reply(writeback_success_msg(new_lang, action_type, conversation.awb, payload), f"{action_type}_confirmed")

        if wb.status == "UNCERTAIN":
            conversation.outcome = ResolutionOutcome.HUMAN_ESCALATION.value
            _transition(conversation, ConversationState.ESCALATED)
            return _finish_reply(writeback_uncertain_msg(new_lang, conversation.awb), "writeback_uncertain")

        # FAILED (4xx rejection)
        conversation.outcome = ResolutionOutcome.HUMAN_ESCALATION.value
        _transition(conversation, ConversationState.ESCALATED)
        pending = {}
        return _finish_reply(writeback_failed_msg(new_lang, conversation.awb), "writeback_failed")

    # =========================================================================
    # 6. CUSTOMER DENIES PENDING ACTION -> COLLECT CORRECTION
    # =========================================================================
    if extracted.intent == "deny" and pending and conversation.state == ConversationState.AWAITING_CONFIRMATION.value:
        pending = {}
        _transition(conversation, ConversationState.COLLECTING_INFORMATION)
        return _finish_reply(edit_after_deny_msg(new_lang, conversation.reason_code), "edit_requested")

    # =========================================================================
    # 7. REFUSAL / DID NOT ORDER -> POLITE CONFIRMATION (NEVER PRESSURE!)
    # =========================================================================
    if extracted.intent in {"refuse_rto", "not_ordered"}:
        reason_text = extracted.refusal_reason or "Customer declined delivery"
        collected["refusal_reason"] = reason_text
        if extracted.intent == "not_ordered":
            add_timeline_event(
                db,
                awb=conversation.awb,
                conversation_id=conversation.id,
                event_type="NOT_ORDERED_REPORTED",
                action_performed="Customer reports they did not place this order (flagged for ops)",
                action_status="WARNING",
            )
        pending = {"action_type": "rto", "payload": {"reason": reason_text}}
        _transition(conversation, ConversationState.AWAITING_CONFIRMATION)
        return _finish_reply(confirm_rto(new_lang, conversation.awb), "confirm_rto")

    # =========================================================================
    # 8. PREPAID REQUEST (enforces per-brand prepaid policy!)
    # =========================================================================
    if extracted.intent == "prepaid_request":
        brand_policy = get_brand_policy(db, ship.brand)
        if not brand_policy["prepaid_enabled"] or "prepaid" not in brand_policy["allowed_actions"]:
            add_timeline_event(
                db,
                awb=conversation.awb,
                conversation_id=conversation.id,
                event_type="BRAND_POLICY_BLOCKED_PREPAID",
                action_performed=f"Prepaid switch disabled for brand '{ship.brand}' — offered re-attempt/return",
                action_status="WARNING",
            )
            _transition(conversation, ConversationState.AWAITING_CUSTOMER)
            unavailable = {
                "en": f"Online payment switching isn't enabled for {ship.brand}. Would you like to schedule a COD re-attempt slot instead, or cancel the order?",
                "hinglish": f"{ship.brand} ke orders ke liye online/prepaid switch abhi enabled nahi hai. Kya aap COD re-attempt slot schedule karna chahenge ya cancel?",
                "hi": f"{ship.brand} ऑर्डर के लिए ऑनलाइन भुगतान सुविधा उपलब्ध नहीं है। क्या आप COD पुनः डिलीवरी स्लॉट बुक करना चाहेंगे या रद्द करें?",
                "ta": f"{ship.brand} ஆர்டர்களுக்கு ஆன்லைன் கட்டண மாற்றம் இல்லை. COD மறு டெலிவரி நேரம் பதிவு செய்யவா அல்லது ரத்து செய்யவா?",
            }
            return _finish_reply(unavailable.get(new_lang, unavailable["en"]), "prepaid_disabled_by_brand")

        pending = {"action_type": "payment_mode", "payload": {"mode": "prepaid"}}
        _transition(conversation, ConversationState.AWAITING_CONFIRMATION)
        add_timeline_event(
            db,
            awb=conversation.awb,
            conversation_id=conversation.id,
            event_type="PREPAID_REQUESTED",
            action_performed="Customer requested online/prepaid payment switch",
            action_status="INFO",
        )
        return _finish_reply(confirm_prepaid(new_lang, conversation.awb, ship.cod_amount), "confirm_prepaid")

    # =========================================================================
    # 9. ADDRESS UPDATE / PINCODE CORRECTION
    # =========================================================================
    if extracted.intent in {"address_update", "pincode_only"}:
        _transition(conversation, ConversationState.COLLECTING_INFORMATION)
        if extracted.line1:
            collected["line1"] = extracted.line1
        if extracted.landmark:
            collected["landmark"] = extracted.landmark
        if extracted.city:
            collected["city"] = extracted.city
        if extracted.pincode:
            collected["pincode"] = extracted.pincode

        city = collected.get("city") or ship.address_city or "Unknown"
        _transition(conversation, ConversationState.VALIDATING_INFORMATION)

        # First check missing structural fields
        if extracted.intent == "pincode_only" and not collected.get("line1"):
            pin_check = validate_pincode_with_tms(collected.get("pincode"), tms=tms)
            if not pin_check.ok:
                bad_pin = collected.pop("pincode", "")
                _transition(conversation, ConversationState.COLLECTING_INFORMATION)
                return _finish_reply(invalid_pincode_msg(new_lang, bad_pin, pin_check.reason), "invalid_pincode")

        val = validate_address_payload(
            line1=collected.get("line1"),
            landmark=collected.get("landmark"),
            pincode=collected.get("pincode"),
            city=city,
            tms=tms,
        )
        if not val.ok:
            if val.error_code in {"INVALID_PINCODE_FORMAT", "INVALID_PINCODE", "UNSERVICEABLE_PINCODE"}:
                bad_pin = collected.pop("pincode", "")
                add_timeline_event(
                    db,
                    awb=conversation.awb,
                    conversation_id=conversation.id,
                    event_type="PINCODE_REJECTED",
                    action_performed=f"Rejected invalid/unserviceable pincode '{bad_pin}'",
                    action_status="WARNING",
                    metadata={"error_code": val.error_code},
                )
                _transition(conversation, ConversationState.COLLECTING_INFORMATION)
                return _finish_reply(invalid_pincode_msg(new_lang, bad_pin, val.reason), "invalid_pincode")
            _transition(conversation, ConversationState.COLLECTING_INFORMATION)
            return _finish_reply(missing_address_fields_msg(new_lang, val.reason or "missing details"), "incomplete_address")

        # Address is valid & pincode is serviceable!
        pending = {
            "action_type": "address",
            "payload": {
                "line1": collected["line1"],
                "landmark": collected["landmark"],
                "city": city,
                "pincode": collected["pincode"],
            },
        }
        add_timeline_event(
            db,
            awb=conversation.awb,
            conversation_id=conversation.id,
            event_type="ADDRESS_VALIDATED",
            action_performed=f"Address validated; pincode {collected['pincode']} verified serviceable",
            action_status="INFO",
        )
        _transition(conversation, ConversationState.AWAITING_CONFIRMATION)
        return _finish_reply(
            confirm_address(new_lang, collected["line1"], collected["landmark"], collected["pincode"]),
            "confirm_address",
        )

    # =========================================================================
    # 10. RE-ATTEMPT SCHEDULING
    # =========================================================================
    if extracted.intent == "reattempt_schedule":
        _transition(conversation, ConversationState.COLLECTING_INFORMATION)
        if extracted.day_offset is not None:
            collected["day_offset"] = extracted.day_offset
            collected.pop("explicit_date", None)
        if extracted.explicit_date:
            collected["explicit_date"] = extracted.explicit_date
            collected.pop("day_offset", None)
        if extracted.slot:
            collected["slot"] = extracted.slot

        _transition(conversation, ConversationState.VALIDATING_INFORMATION)
        val = validate_reattempt_date_and_slot(
            day_offset=collected.get("day_offset"),
            explicit_date=collected.get("explicit_date"),
            slot=collected.get("slot"),
        )
        if not val.ok:
            suggestions = val.suggested_dates or [d.isoformat() for d in valid_reattempt_dates()]
            if val.error_code == "MISSING_SLOT":
                _transition(conversation, ConversationState.COLLECTING_INFORMATION)
                return _finish_reply(ask_missing_slot_msg(new_lang, val.normalized_date or ""), "ask_slot")
            if val.error_code == "MISSING_DATE":
                _transition(conversation, ConversationState.COLLECTING_INFORMATION)
                return _finish_reply(ask_missing_date_msg(new_lang, collected.get("slot", ""), suggestions), "ask_date")
            if val.error_code == "SUNDAY_UNAVAILABLE":
                bad = collected.pop("explicit_date", None) or str(collected.pop("day_offset", "Sunday"))
                add_timeline_event(
                    db,
                    awb=conversation.awb,
                    conversation_id=conversation.id,
                    event_type="SLOT_REJECTED_SUNDAY",
                    action_performed="Requested date falls on Sunday — offered alternative dates",
                    action_status="WARNING",
                )
                _transition(conversation, ConversationState.COLLECTING_INFORMATION)
                return _finish_reply(sunday_or_invalid_date_msg(new_lang, bad, suggestions, is_sunday=True), "invalid_date")
            collected.pop("explicit_date", None)
            collected.pop("day_offset", None)
            _transition(conversation, ConversationState.COLLECTING_INFORMATION)
            return _finish_reply(sunday_or_invalid_date_msg(new_lang, "", suggestions, is_sunday=False), "invalid_date")

        target_date = val.normalized_date or ""
        slot = collected["slot"]
        pending = {
            "action_type": "reattempt",
            "payload": {
                "date": target_date,
                "slot": slot,
                "note": f"Confirmed via NDR Rescue Agent ({new_lang})",
            },
        }
        add_timeline_event(
            db,
            awb=conversation.awb,
            conversation_id=conversation.id,
            event_type="DELIVERY_SLOT_VALIDATED",
            action_performed=f"Delivery slot validated: {target_date} ({slot})",
            action_status="INFO",
        )
        _transition(conversation, ConversationState.AWAITING_CONFIRMATION)
        return _finish_reply(confirm_reattempt(new_lang, target_date, slot), "confirm_reattempt")

    # =========================================================================
    # 11. DEFAULT CLARIFICATION
    # =========================================================================
    _transition(conversation, ConversationState.AWAITING_CUSTOMER)
    return _finish_reply(fallback_clarify_msg(new_lang, conversation.reason_code), "clarify")
