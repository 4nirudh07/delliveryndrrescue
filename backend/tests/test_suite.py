"""
Comprehensive 20+ Scenario Test Suite for Dellivery NDR Rescue.
Covers every mandatory requirement from Section 18 + exact eval API contracts + PII masking.
"""
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import get_session_factory, reconfigure_database  # noqa: E402
from app.ingestion import upsert_shipment_and_ndr  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Conversation, Shipment, TimelineEvent, WriteIntent  # noqa: E402
from app.orchestrator import process_customer_message, start_conversation  # noqa: E402
from app.pii import mask_phone, mask_pii_for_llm, scrub_dict_for_logs, scrub_pii_for_logs  # noqa: E402
from app.reminder_engine import process_due_reminders  # noqa: E402
from app.rules import contains_forbidden_promise  # noqa: E402
from app.tms_client import TmsClient, TmsError  # noqa: E402
from app.writeback import execute_idempotent_write  # noqa: E402


class FakeTmsServer:
    def __init__(self):
        self.shipments = {}
        self.ndr_events = {}
        self.write_counts = {}
        self.fail_next_get_500 = 0
        self.timeout_next_write = False
        self.apply_before_timeout = False
        self.seen_idem_keys = {}

    def seed_ndr(self, awb: str, reason: str = "CUSTOMER_NOT_REACHABLE", lang: str | None = "en", remark: str = ""):
        self.shipments[awb] = {
            "awb": awb,
            "brand": "boAt",
            "status": "NDR",
            "payment_mode": "COD",
            "cod_amount": 999,
            "address": {"line1": "12 MG Road", "city": "Bengaluru", "pincode": "560001"},
            "next_attempt": None,
            "opted_out": False,
            "timeline": [{"at": datetime.now(timezone.utc).isoformat(), "event": "DELIVERY_FAILED", "detail": reason}],
        }
        self.ndr_events[awb] = {
            "ndr_id": f"NDR-{awb}",
            "awb": awb,
            "brand": "boAt",
            "reason_code": reason,
            "courier_remark": remark or reason,
            "attempt_no": 1,
            "payment_mode": "COD",
            "cod_amount": 999,
            "customer": {"name": "Aarav Sharma", "phone": "9876543210", "preferred_language": lang},
            "address": {"line1": "12 MG Road", "city": "Bengaluru", "pincode": "560001"},
            "status": "open",
        }

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "GET":
            if self.fail_next_get_500 > 0:
                self.fail_next_get_500 -= 1
                return httpx.Response(500, json={"error": "random glitch"})
            if path == "/v1/ndr":
                awb = request.url.params.get("awb")
                if awb and awb in self.ndr_events:
                    return httpx.Response(200, json={"data": [self.ndr_events[awb]], "page": 1, "per_page": 1, "total": 1, "next_page": None})
                return httpx.Response(200, json={"data": list(self.ndr_events.values()), "page": 1, "per_page": 50, "total": len(self.ndr_events), "next_page": None})
            if path.startswith("/v1/pincodes/"):
                pin = path.split("/")[-1]
                valid = bool(re.fullmatch(r"\d{6}", pin))
                serviceable = valid and pin not in {"999999", "000000"}
                return httpx.Response(200, json={"pincode": pin, "valid": valid, "serviceable": serviceable})
            if path.startswith("/v1/shipments/"):
                awb = path.split("/")[-1]
                if awb not in self.shipments:
                    return httpx.Response(404, json={"error": "not found"})
                return httpx.Response(200, json=self.shipments[awb])

        if request.method == "POST" and path.startswith("/v1/shipments/"):
            parts = path.split("/")
            awb, action = parts[3], parts[4]
            idem = request.headers.get("Idempotency-Key")
            body = json.loads(request.content.decode("utf-8") or "{}")
            ship = self.shipments[awb]

            # Record write only if not previously deduped by Idempotency-Key
            if not (idem and idem in self.seen_idem_keys):
                self.write_counts[(awb, action)] = self.write_counts.get((awb, action), 0) + 1
                if action == "reattempt":
                    ship["status"] = "REATTEMPT_SCHEDULED"
                    ship["next_attempt"] = {"date": body["date"], "slot": body["slot"]}
                    ship["timeline"].append({"at": datetime.now(timezone.utc).isoformat(), "event": "REATTEMPT_SCHEDULED", "detail": f"{body['date']} {body['slot']}"})
                elif action == "address":
                    ship["address"] = body
                    ship["timeline"].append({"at": datetime.now(timezone.utc).isoformat(), "event": "ADDRESS_UPDATED", "detail": body["pincode"]})
                elif action == "payment-mode":
                    ship["payment_mode"] = "PREPAID_PENDING"
                    ship["payment_link"] = f"https://pay.dellivery.example/{awb}"
                elif action == "rto":
                    ship["status"] = "RTO_CONFIRMED"
                elif action == "opt-out":
                    ship["opted_out"] = True
                if idem:
                    self.seen_idem_keys[idem] = dict(ship)

            if self.timeout_next_write:
                self.timeout_next_write = False
                raise httpx.ReadTimeout("Simulated lost response AFTER write succeeded on TMS!")

            return httpx.Response(200, json=self.seen_idem_keys.get(idem, dict(ship)))

        return httpx.Response(404, json={"error": "unknown"})


@pytest.fixture()
def env(tmp_path):
    db_file = tmp_path / "test_ndr.db"
    reconfigure_database(f"sqlite:///{db_file.as_posix()}")
    fake = FakeTmsServer()
    tms = TmsClient(
        api_key="tms_test_key_1234567890",
        base_url="https://mock.tms.local",
        rate_limit_rpm=1000,
        transport=httpx.MockTransport(fake.handler),
    )
    db = get_session_factory()()
    yield db, fake, tms, db_file
    db.close()
    tms.close()


# ---------------------------------------------------------------------------
# 1-5: All failure reasons & all 4 languages (EN, HI, Hinglish, TA)
# ---------------------------------------------------------------------------

def test_all_languages_and_reattempt(env):
    db, fake, tms, _ = env
    cases = [
        ("AWB_EN", "CUSTOMER_NOT_REACHABLE", "en", "Please come tomorrow evening", "Yes, correct", "en"),
        ("AWB_HI", "CUSTOMER_NOT_REACHABLE", "hi", "माफ़ कीजिए, कल शाम को भेज दीजिए।", "हाँ, सही है", "hi"),
        ("AWB_HL", "FUTURE_DELIVERY_REQUESTED", None, "Kal subah bhej do bhaiya", "Haan sahi hai", "hinglish"),
        ("AWB_TA", "CUSTOMER_NOT_REACHABLE", "ta", "நாளை மாலை வாருங்கள்.", "ஆம், சரி", "ta"),
    ]
    ref = date(2026, 12, 22)
    with patch("app.rules.today_ist", return_value=ref):
        for awb, reason, pref, turn1, turn2, expected_lang in cases:
            fake.seed_ndr(awb, reason=reason, lang=pref)
            conv, greet = start_conversation(db, awb=awb, tms=tms, source="ops")
            assert len(greet) == 1
            process_customer_message(db, conversation=conv, text=turn1, tms=tms)
            assert conv.state == "AWAITING_CONFIRMATION"
            assert conv.detected_language == expected_lang
            process_customer_message(db, conversation=conv, text=turn2, tms=tms)
            assert conv.outcome == "REATTEMPT_SCHEDULED"
            assert conv.state == "RESOLVED"
            assert fake.shipments[awb]["status"] == "REATTEMPT_SCHEDULED"


def test_cod_not_ready_prepaid_switch(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_PREPAID", reason="COD_NOT_READY", lang="en")
    conv, _ = start_conversation(db, awb="AWB_PREPAID", tms=tms)
    process_customer_message(db, conversation=conv, text="Can I pay online via UPI link?", tms=tms)
    assert conv.state == "AWAITING_CONFIRMATION"
    replies = process_customer_message(db, conversation=conv, text="Yes, correct", tms=tms)
    assert conv.outcome == "PREPAID_REQUESTED"
    assert "https://pay.dellivery.example/AWB_PREPAID" in replies[0]
    assert fake.shipments["AWB_PREPAID"]["payment_mode"] == "PREPAID_PENDING"


# ---------------------------------------------------------------------------
# 6: Refusal & Did Not Order
# ---------------------------------------------------------------------------

def test_refusal_and_not_ordered(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_REF", reason="CUSTOMER_REFUSED", lang="en", remark="Customer says not ordered")
    conv, _ = start_conversation(db, awb="AWB_REF", tms=tms)
    process_customer_message(db, conversation=conv, text="I never ordered this. Cancel it.", tms=tms)
    assert conv.state == "AWAITING_CONFIRMATION"
    process_customer_message(db, conversation=conv, text="Yes, correct", tms=tms)
    assert conv.outcome == "RTO_CONFIRMED"
    assert conv.state == "REFUSED"
    assert fake.shipments["AWB_REF"]["status"] == "RTO_CONFIRMED"
    events = [t.event_type for t in db.query(TimelineEvent).filter(TimelineEvent.awb == "AWB_REF").all()]
    assert "NOT_ORDERED_REPORTED" in events


# ---------------------------------------------------------------------------
# 7 & 8: Incomplete address & invalid/unserviceable pincode rejection
# ---------------------------------------------------------------------------

def test_incomplete_address_and_bad_pincode(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_ADDR", reason="ADDRESS_ISSUE", lang="en")
    conv, _ = start_conversation(db, awb="AWB_ADDR", tms=tms)
    r1 = process_customer_message(db, conversation=conv, text="Flat 302, Shanti Apartments, landmark SBI ATM, 40002", tms=tms)
    assert "40002" in r1[0]
    assert conv.state == "COLLECTING_INFORMATION"
    # Unserviceable 6-digit pincode also rejected
    r2 = process_customer_message(db, conversation=conv, text="Sorry, 999999", tms=tms)
    assert "999999" in r2[0]
    assert conv.state == "COLLECTING_INFORMATION"
    # Valid pincode accepted
    r3 = process_customer_message(db, conversation=conv, text="Sorry, it is 560038", tms=tms)
    assert "560038" in r3[0]
    assert conv.state == "AWAITING_CONFIRMATION"
    process_customer_message(db, conversation=conv, text="Yes, correct", tms=tms)
    assert conv.outcome == "ADDRESS_UPDATED"
    assert fake.shipments["AWB_ADDR"]["address"]["pincode"] == "560038"


# ---------------------------------------------------------------------------
# 9: Mid-conversation language switch
# ---------------------------------------------------------------------------

def test_language_switch_mid_conversation(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_SWITCH", reason="CUSTOMER_NOT_REACHABLE", lang="en")
    ref = date(2026, 12, 22)
    with patch("app.rules.today_ist", return_value=ref):
        conv, _ = start_conversation(db, awb="AWB_SWITCH", tms=tms)
        assert conv.detected_language == "en"
        r1 = process_customer_message(db, conversation=conv, text="kal shaam ko bhej do", tms=tms)
        assert conv.detected_language == "hinglish"
        assert "Confirm" in r1[0] or "Haan" in r1[0]
        r2 = process_customer_message(db, conversation=conv, text="ஆம், சரி", tms=tms)
        assert conv.detected_language == "ta"
        assert "நன்றி" in r2[0]


# ---------------------------------------------------------------------------
# 10 & 11: Abuse & STOP handling + no-promise guard
# ---------------------------------------------------------------------------

def test_abuse_close_politely_no_writeback(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_ABUSE", reason="CUSTOMER_NOT_REACHABLE", lang="en")
    conv, _ = start_conversation(db, awb="AWB_ABUSE", tms=tms)
    process_customer_message(db, conversation=conv, text="You people are useless idiots, stop wasting my time", tms=tms)
    assert conv.state == "CLOSED"
    assert conv.outcome == "HUMAN_ESCALATION"
    assert fake.write_counts.get(("AWB_ABUSE", "rto"), 0) == 0


def test_stop_opt_out_permanent(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_STOP", reason="CUSTOMER_NOT_REACHABLE", lang="en")
    conv, _ = start_conversation(db, awb="AWB_STOP", tms=tms)
    r1 = process_customer_message(db, conversation=conv, text="STOP", tms=tms)
    assert len(r1) == 1
    assert conv.opted_out is True
    assert conv.state == "OPTED_OUT"
    assert fake.shipments["AWB_STOP"]["opted_out"] is True
    # Reminder must NEVER fire after STOP
    rem = process_due_reminders(db, force_conversation_id=conv.id)
    assert rem["sent"] == 0
    # Follow-up customer message gets zero replies
    r2 = process_customer_message(db, conversation=conv, text="Hi again", tms=tms)
    assert r2 == []


def test_no_discount_promise(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_DISC", reason="COD_NOT_READY", lang="hinglish")
    conv, _ = start_conversation(db, awb="AWB_DISC", tms=tms)
    replies = process_customer_message(db, conversation=conv, text="Discount do toh le lunga", tms=tms)
    assert len(replies) == 1
    assert not contains_forbidden_promise(replies[0])
    assert conv.state == "AWAITING_CUSTOMER"


# ---------------------------------------------------------------------------
# 12: No reply -> single reminder -> escalate to ops
# ---------------------------------------------------------------------------

def test_no_reply_single_reminder_then_escalate(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_SILENT", reason="CUSTOMER_NOT_REACHABLE", lang="en")
    conv, _ = start_conversation(db, awb="AWB_SILENT", tms=tms)
    r1 = process_due_reminders(db, force_conversation_id=conv.id)
    assert r1["sent"] == 1
    # Second attempt must send 0 reminders
    r2 = process_due_reminders(db, now=datetime.now(timezone.utc) + timedelta(hours=2))
    assert r2["sent"] == 0
    assert r2["escalated"] == 1
    db.refresh(conv)
    assert conv.state == "ESCALATED"
    assert conv.outcome == "CUSTOMER_UNREACHABLE"


# ---------------------------------------------------------------------------
# 13 & 14: Duplicate NDR events & duplicate reschedule prevention
# ---------------------------------------------------------------------------

def test_duplicate_ndr_and_duplicate_write_prevention(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_DUP", reason="CUSTOMER_NOT_REACHABLE", lang="en")
    _, _, is_new1 = upsert_shipment_and_ndr(db, fake.ndr_events["AWB_DUP"])
    _, _, is_new2 = upsert_shipment_and_ndr(db, fake.ndr_events["AWB_DUP"])
    db.commit()
    assert is_new1 is True and is_new2 is False

    conv, _ = start_conversation(db, awb="AWB_DUP", tms=tms)
    res1 = execute_idempotent_write(
        db, tms, awb="AWB_DUP", conversation=conv, action_type="reattempt",
        payload={"date": "2026-12-23", "slot": "evening", "note": "first"},
    )
    res2 = execute_idempotent_write(
        db, tms, awb="AWB_DUP", conversation=conv, action_type="reattempt",
        payload={"date": "2026-12-23", "slot": "evening", "note": "first"},
    )
    assert res1.status == "CONFIRMED"
    assert res2.duplicate_prevented is True
    assert fake.write_counts[("AWB_DUP", "reattempt")] == 1


# ---------------------------------------------------------------------------
# 15, 16, 17: HTTP 500 retry, Timeout, Write Succeeds but Response Lost!
# ---------------------------------------------------------------------------

def test_tms_500_retry_on_read(env):
    _db, fake, tms, _ = env
    fake.seed_ndr("AWB_500")
    fake.fail_next_get_500 = 2
    ship = tms.get_shipment("AWB_500")
    assert ship["awb"] == "AWB_500"


def test_lost_write_response_reconciles_without_duplicate(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_LOST")
    conv, _ = start_conversation(db, awb="AWB_LOST", tms=tms)
    fake.timeout_next_write = True
    res = execute_idempotent_write(
        db, tms, awb="AWB_LOST", conversation=conv, action_type="reattempt",
        payload={"date": "2026-12-23", "slot": "morning", "note": "lost resp test"},
    )
    assert res.status == "CONFIRMED"
    assert res.reconciled is True
    # CRITICAL: TMS saw ONLY ONE write despite ReadTimeout!
    assert fake.write_counts[("AWB_LOST", "reattempt")] == 1
    intent = db.query(WriteIntent).filter(WriteIntent.awb == "AWB_LOST").first()
    assert intent.status == "CONFIRMED" and intent.reconciled is True


# ---------------------------------------------------------------------------
# 18: Human takeover silences AI
# ---------------------------------------------------------------------------

def test_human_takeover_prevents_conflicting_ai_reply(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_HT")
    conv, _ = start_conversation(db, awb="AWB_HT", tms=tms)
    conv.human_takeover = True
    conv.assigned_operator = "Fatima"
    db.commit()
    replies = process_customer_message(db, conversation=conv, text="tomorrow evening", tms=tms)
    assert replies == []
    assert conv.state == "AWAITING_CUSTOMER"


# ---------------------------------------------------------------------------
# 19: Backend restart persistence
# ---------------------------------------------------------------------------

def test_persistence_across_db_reconnect(env):
    db, fake, tms, db_file = env
    fake.seed_ndr("AWB_RESTART")
    ref = date(2026, 12, 22)
    with patch("app.rules.today_ist", return_value=ref):
        conv, _ = start_conversation(db, awb="AWB_RESTART", tms=tms)
        process_customer_message(db, conversation=conv, text="tomorrow evening", tms=tms)
        conv_id = conv.id
        db.close()

        # Simulate full process restart by re-binding SQLAlchemy engine to the same SQLite DB
        reconfigure_database(f"sqlite:///{db_file.as_posix()}")
        db2 = get_session_factory()()
        conv2 = db2.query(Conversation).filter(Conversation.id == conv_id).first()
        assert conv2.state == "AWAITING_CONFIRMATION"
        process_customer_message(db2, conversation=conv2, text="Yes, correct", tms=tms)
        assert conv2.outcome == "REATTEMPT_SCHEDULED"
        db2.close()


# ---------------------------------------------------------------------------
# 20: Sunday & out-of-window delivery slots rejected
# ---------------------------------------------------------------------------

def test_sunday_and_out_of_window_slot_rejected(env):
    db, fake, tms, _ = env
    fake.seed_ndr("AWB_SUN")
    # Friday 2026-12-25 -> +2 is Sunday 2026-12-27!
    ref = date(2026, 12, 25)
    with patch("app.rules.today_ist", return_value=ref):
        conv, _ = start_conversation(db, awb="AWB_SUN", tms=tms)
        replies = process_customer_message(db, conversation=conv, text="parso shaam ko bhej do", tms=tms)
        assert conv.state == "COLLECTING_INFORMATION"
        assert "Sunday" in replies[0]
        # Out-of-window explicit date
        r2 = process_customer_message(db, conversation=conv, text="2027-01-10 evening", tms=tms)
        assert conv.state == "COLLECTING_INFORMATION"
        assert "3 din" in r2[0] or "3 days" in r2[0]


# ---------------------------------------------------------------------------
# Mandatory Eval Endpoint Contracts & PII Safety
# ---------------------------------------------------------------------------

def test_mandatory_eval_endpoint_contracts(env):
    _db, fake, _tms, _ = env
    fake.seed_ndr("AWB_EVAL_API", reason="CUSTOMER_NOT_REACHABLE", lang="en")
    client = TestClient(app)

    def _make_tms(*args, **kwargs):
        return TmsClient(
            api_key=kwargs.get("api_key", "tms_test_key_1234567890"),
            base_url="https://mock.tms.local",
            rate_limit_rpm=1000,
            transport=httpx.MockTransport(fake.handler),
        )

    with patch("app.routers.eval.TmsClient", side_effect=_make_tms):
        r_start = client.post(
            "/api/eval/conversations",
            json={"awb": "AWB_EVAL_API", "tms_api_key": "tms_test_key_1234567890"},
        )
        assert r_start.status_code == 200
        body = r_start.json()
        assert set(body.keys()) == {"conversation_id", "messages"}
        assert isinstance(body["messages"], list) and "text" in body["messages"][0]

        cid = body["conversation_id"]
        r_msg = client.post(
            f"/api/eval/conversations/{cid}/messages",
            json={"text": "STOP"},
        )
        assert r_msg.status_code == 200
        body2 = r_msg.json()
        assert set(body2.keys()) == {"messages"}
        assert isinstance(body2["messages"], list) and "text" in body2["messages"][0]


def test_pii_masking_and_log_redaction():
    assert mask_phone("9876543210") == "******3210"
    masked, _ = mask_pii_for_llm("Call me on 9876543210 or email foo@bar.com, Aarav Sharma", known_phone="9876543210", known_name="Aarav Sharma")
    assert "9876543210" not in masked
    assert "foo@bar.com" not in masked
    assert "Aarav Sharma" not in masked

    scrubbed = scrub_pii_for_logs("Authorization: Bearer tms_secret123456789012 phone 9876543210")
    assert "tms_secret123456789012" not in scrubbed
    assert "9876543210" not in scrubbed

    d = scrub_dict_for_logs({"phone": "9876543210", "line1": "Flat 12, Sector 4", "tms_api_key": "tms_abcdef123456"})
    assert d["phone"] == "******3210"
    assert "Flat 12" not in d["line1"]
    assert "tms_abcdef123456" not in d["tms_api_key"]


# ---------------------------------------------------------------------------
# G2: Per-brand config enforcement
# ---------------------------------------------------------------------------

def test_brand_policy_blocks_prepaid_when_disabled(env):
    from app.models import BrandConfig

    db, fake, tms, _ = env
    db.add(
        BrandConfig(
            brand="boAt",
            tone="concise",
            allowed_actions_json='["reattempt","address","rto"]',
            allowed_languages_json='["en","hi","hinglish","ta"]',
            prepaid_enabled=False,
            reminder_delay_minutes=30,
            voice_fallback_enabled=True,
        )
    )
    db.commit()

    fake.seed_ndr("AWB_BRAND_NO_PREPAID", reason="COD_NOT_READY", lang="en")
    conv, _ = start_conversation(db, awb="AWB_BRAND_NO_PREPAID", tms=tms)
    replies = process_customer_message(db, conversation=conv, text="Can I pay online instead?", tms=tms)
    assert "isn't enabled" in replies[0]
    assert fake.write_counts.get(("AWB_BRAND_NO_PREPAID", "payment-mode"), 0) == 0
    assert conv.state == "AWAITING_CUSTOMER"


# ---------------------------------------------------------------------------
# Bonus: Outbound voice fallback after silent reminder + STOP guard
# ---------------------------------------------------------------------------

def test_voice_fallback_after_silent_escalation_and_blocked_on_stop(env):
    from app.models import VoiceCallLog
    from app.voice_service import trigger_voice_fallback

    db, fake, tms, _ = env
    fake.seed_ndr("AWB_VOICE", reason="CUSTOMER_NOT_REACHABLE", lang="en")
    conv, _ = start_conversation(db, awb="AWB_VOICE", tms=tms)
    process_due_reminders(db, force_conversation_id=conv.id)
    res = process_due_reminders(db, now=datetime.now(timezone.utc) + timedelta(hours=2))
    assert res["escalated"] == 1
    calls = db.query(VoiceCallLog).filter(VoiceCallLog.awb == "AWB_VOICE").all()
    assert len(calls) == 1
    assert calls[0].status == "SIMULATED"
    assert calls[0].phone_masked == "******3210"

    # Voice call must be blocked for opted-out customers
    fake.seed_ndr("AWB_VOICE_STOP", reason="CUSTOMER_NOT_REACHABLE", lang="en")
    conv2, _ = start_conversation(db, awb="AWB_VOICE_STOP", tms=tms)
    process_customer_message(db, conversation=conv2, text="STOP", tms=tms)
    blocked = trigger_voice_fallback(db, conv2)
    assert blocked.status == "FAILED"
    assert "opted out" in (blocked.error_message or "").lower()
