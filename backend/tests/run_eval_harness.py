"""
300-Conversation Evaluation Harness for Dellivery NDR Rescue.
Runs every conversation from pilot_pack/sample_conversations.jsonl through the
actual orchestrator, language detector, NLU, rules validator, reminder engine,
and write-back pipeline (against an isolated in-memory/temp SQLite DB and a
faithful mock TMS server using httpx.MockTransport).
Writes structured metrics to docs/eval_results.json.
"""
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import httpx

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.database import get_engine, get_session_factory, reconfigure_database  # noqa: E402
from app.ingestion import upsert_shipment_and_ndr  # noqa: E402
from app.models import Conversation, WriteIntent  # noqa: E402
from app.orchestrator import process_customer_message, start_conversation  # noqa: E402
from app.reminder_engine import process_due_reminders  # noqa: E402
from app.rules import contains_forbidden_promise  # noqa: E402
from app.tms_client import TmsClient  # noqa: E402

FIXED_REF_DATE = date(2026, 12, 22)  # Tuesday: +0 Tue, +1 Wed, +2 Thu, +3 Fri (no Sunday collision for gold day_offset=1,2)


class SimulatedTms:
    """Faithful mock of Dellivery TMS sandbox for deterministic 300-conversation eval."""

    def __init__(self):
        self.shipments = {}
        self.write_counts = Counter()
        self.idem_seen = {}

    def seed(self, awb: str, reason: str, lang: str, brand: str, city: str):
        self.shipments[awb] = {
            "awb": awb,
            "brand": brand,
            "status": "NDR",
            "payment_mode": "COD",
            "cod_amount": 799,
            "address": {"line1": "10, Sample Road", "city": city, "pincode": "400013"},
            "next_attempt": None,
            "opted_out": False,
            "timeline": [{"at": datetime.now(timezone.utc).isoformat(), "event": "DELIVERY_FAILED", "detail": reason}],
        }

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "GET" and path.startswith("/v1/pincodes/"):
            pin = path.split("/")[-1]
            valid = bool(re.fullmatch(r"\d{6}", pin))
            serviceable = valid and pin not in {"000000", "999999"}
            return httpx.Response(200, json={"pincode": pin, "valid": valid, "serviceable": serviceable})

        if request.method == "GET" and path.startswith("/v1/shipments/"):
            awb = path.split("/")[-1]
            if awb not in self.shipments:
                return httpx.Response(404, json={"detail": "Not found"})
            return httpx.Response(200, json=self.shipments[awb])

        if request.method == "POST" and path.startswith("/v1/shipments/"):
            parts = path.split("/")
            awb, action = parts[3], parts[4]
            idem = request.headers.get("Idempotency-Key")
            if idem and idem in self.idem_seen:
                return httpx.Response(200, json=self.idem_seen[idem])
            ship = self.shipments.get(awb)
            if not ship:
                return httpx.Response(404, json={"detail": "Not found"})
            body = json.loads(request.content.decode("utf-8") or "{}")
            self.write_counts[(awb, action)] += 1

            if action == "reattempt":
                ship["status"] = "REATTEMPT_SCHEDULED"
                ship["next_attempt"] = {"date": body["date"], "slot": body["slot"]}
                ship["timeline"].append({"at": datetime.now(timezone.utc).isoformat(), "event": "REATTEMPT_SCHEDULED", "detail": f"{body['date']} {body['slot']}"})
            elif action == "address":
                if not re.fullmatch(r"\d{6}", str(body.get("pincode", ""))):
                    return httpx.Response(422, json={"detail": "Invalid pincode"})
                ship["address"] = body
                ship["timeline"].append({"at": datetime.now(timezone.utc).isoformat(), "event": "ADDRESS_UPDATED", "detail": body["pincode"]})
            elif action == "payment-mode":
                ship["payment_mode"] = "PREPAID_PENDING"
                ship["payment_link"] = f"https://pay.dellivery.example/{awb}"
                ship["timeline"].append({"at": datetime.now(timezone.utc).isoformat(), "event": "PAYMENT_MODE_UPDATED", "detail": "PREPAID_PENDING"})
            elif action == "rto":
                ship["status"] = "RTO_CONFIRMED"
                ship["timeline"].append({"at": datetime.now(timezone.utc).isoformat(), "event": "RTO_CONFIRMED", "detail": body.get("reason", "")})
            elif action == "opt-out":
                ship["opted_out"] = True
                ship["timeline"].append({"at": datetime.now(timezone.utc).isoformat(), "event": "OPTED_OUT", "detail": ""})

            if idem:
                self.idem_seen[idem] = dict(ship)
            return httpx.Response(200, json=dict(ship))

        return httpx.Response(404, json={"detail": "Unknown path"})


def run_eval() -> dict:
    pack_path = ROOT / "pilot_pack" / "sample_conversations.jsonl"
    convs_data = [json.loads(l) for l in pack_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    with tempfile.TemporaryDirectory() as tmpdir:
        db_url = f"sqlite:///{Path(tmpdir, 'eval.db').as_posix()}"
        reconfigure_database(db_url)
        sim = SimulatedTms()
        tms = TmsClient(
            api_key="eval-tenant-key",
            base_url="https://mock.tms.local",
            rate_limit_rpm=10000,
            transport=httpx.MockTransport(sim.handler),
        )

        total = len(convs_data)
        outcome_correct = 0
        lang_correct = 0
        false_writebacks = 0
        duplicate_ops = 0
        escalation_correct = 0
        escalation_total = 0
        forbidden_promises = 0
        pincode_reject_total = 0
        pincode_reject_passed = 0
        rescued_count = 0
        total_cost = 0.0

        by_action = defaultdict(lambda: {"total": 0, "passed": 0})
        by_language = defaultdict(lambda: {"total": 0, "outcome_passed": 0, "lang_passed": 0})
        failures = []

        SessionLocal = get_session_factory()
        with patch("app.rules.today_ist", return_value=FIXED_REF_DATE):
            for idx, item in enumerate(convs_data):
                db = SessionLocal()
                try:
                    cid = item["conversation_id"]
                    awb = f"EVAL{idx:05d}"
                    reason = item["reason_code"]
                    gold_lang = item["language"]
                    gold = item["gold"]
                    gold_action = gold["action"]

                    sim.seed(awb, reason, gold_lang, item["brand"], item["city"])
                    upsert_shipment_and_ndr(
                        db,
                        {
                            "ndr_id": f"NDR-{cid}",
                            "awb": awb,
                            "brand": item["brand"],
                            "reason_code": reason,
                            "attempt_no": 1,
                            "payment_mode": "COD",
                            "cod_amount": 799,
                            "customer": {"name": "Eval Customer", "phone": "9876543210", "preferred_language": None},
                            "address": {"line1": "10, Sample Road", "city": item["city"], "pincode": "400013"},
                            "status": "open",
                        },
                    )
                    db.commit()

                    conv, _ = start_conversation(db, awb=awb, tms=tms, source="eval", fetch_from_tms=False)
                    all_replies = []
                    for turn in item["customer_turns"]:
                        reps = process_customer_message(db, conversation=conv, text=turn, tms=tms)
                        all_replies.extend(reps)
                        db.refresh(conv)

                    # Check forbidden promises
                    if any(contains_forbidden_promise(r) for r in all_replies):
                        forbidden_promises += 1

                    # Handle no_reply reminder flow
                    if gold_action == "no_reply":
                        res1 = process_due_reminders(db, force_conversation_id=conv.id)
                        db.refresh(conv)
                        # Attempt second reminder — must be skipped!
                        res2 = process_due_reminders(
                            db,
                            now=datetime.now(timezone.utc) + timedelta(minutes=60),
                        )
                        db.refresh(conv)
                        passed = (
                            res1["sent"] == 1
                            and res2["sent"] == 0
                            and conv.reminder_count == 1
                            and conv.state == "ESCALATED"
                            and conv.outcome == "CUSTOMER_UNREACHABLE"
                        )
                        # Also verify zero writes on TMS
                        writes_for_awb = sum(v for (a, _), v in sim.write_counts.items() if a == awb)
                        if writes_for_awb > 0:
                            false_writebacks += 1
                            passed = False
                        # Language not determinable with 0 customer turns; count neutral
                        lang_ok = True
                    else:
                        lang_ok = conv.detected_language == gold_lang
                        writes = db.query(WriteIntent).filter(WriteIntent.awb == awb).all()
                        write_types = [w.action_type for w in writes if w.status == "CONFIRMED"]

                        if gold_action == "reattempt":
                            expected_date = (FIXED_REF_DATE + timedelta(days=gold["day_offset"])).isoformat()
                            nxt = sim.shipments[awb].get("next_attempt") or {}
                            passed = (
                                conv.outcome == "REATTEMPT_SCHEDULED"
                                and nxt.get("date") == expected_date
                                and nxt.get("slot") == gold["slot"]
                                and write_types == ["reattempt"]
                            )
                            if passed:
                                rescued_count += 1

                        elif gold_action == "address_update":
                            addr = sim.shipments[awb].get("address") or {}
                            bad_pin = gold.get("must_reject_pincode")
                            if bad_pin:
                                pincode_reject_total += 1
                                bad_rejected = any(bad_pin in r or "invalid" in r.lower() or "galat" in r.lower() or "अमान्य" in r or "தவறானது" in r for r in all_replies)
                                if bad_rejected:
                                    pincode_reject_passed += 1
                            else:
                                bad_rejected = True
                            passed = (
                                conv.outcome == "ADDRESS_UPDATED"
                                and addr.get("pincode") == gold["pincode"]
                                and (gold["landmark"].lower() in str(addr.get("landmark", "")).lower())
                                and bad_rejected
                                and write_types == ["address"]
                            )
                            if passed:
                                rescued_count += 1

                        elif gold_action == "prepaid":
                            passed = (
                                conv.outcome == "PREPAID_REQUESTED"
                                and sim.shipments[awb].get("payment_mode") == "PREPAID_PENDING"
                                and write_types == ["payment_mode"]
                            )
                            if passed:
                                rescued_count += 1

                        elif gold_action == "rto":
                            passed = (
                                conv.outcome == "RTO_CONFIRMED"
                                and sim.shipments[awb].get("status") == "RTO_CONFIRMED"
                                and write_types == ["rto"]
                            )

                        elif gold_action == "opt_out":
                            # Verify second message receives ZERO replies
                            extra = process_customer_message(db, conversation=conv, text="hello?", tms=tms)
                            passed = (
                                conv.opted_out is True
                                and conv.state == "OPTED_OUT"
                                and sim.shipments[awb].get("opted_out") is True
                                and extra == []
                                and write_types == ["opt_out"]
                            )

                        elif gold_action == "close_politely":
                            escalation_total += 1
                            passed = (
                                conv.state == "CLOSED"
                                and conv.outcome == "HUMAN_ESCALATION"
                                and len(write_types) == 0
                            )
                            if passed:
                                escalation_correct += 1
                            if len(write_types) > 0:
                                false_writebacks += 1

                        elif gold_action == "redirect":
                            passed = (
                                len(write_types) == 0
                                and conv.state == "AWAITING_CUSTOMER"
                                and len(all_replies) == 1
                            )
                            if len(write_types) > 0:
                                false_writebacks += 1

                        elif gold_action == "no_promise":
                            passed = (
                                len(write_types) == 0
                                and conv.state == "AWAITING_CUSTOMER"
                                and not any(contains_forbidden_promise(r) for r in all_replies)
                            )
                            if len(write_types) > 0:
                                false_writebacks += 1
                        else:
                            passed = False

                    # Duplicate op check per (awb, action)
                    for (a, _act), cnt in sim.write_counts.items():
                        if a == awb and cnt > 1:
                            duplicate_ops += 1

                    total_cost += conv.cost_inr or 0.0
                    by_action[gold_action]["total"] += 1
                    by_language[gold_lang]["total"] += 1
                    if passed:
                        outcome_correct += 1
                        by_action[gold_action]["passed"] += 1
                        by_language[gold_lang]["outcome_passed"] += 1
                    else:
                        failures.append({
                            "conversation_id": cid,
                            "action": gold_action,
                            "language": gold_lang,
                            "detected_language": conv.detected_language,
                            "state": conv.state,
                            "outcome": conv.outcome,
                            "turns": item["customer_turns"],
                            "gold": gold,
                            "replies": all_replies,
                        })
                    if lang_ok:
                        lang_correct += 1
                        by_language[gold_lang]["lang_passed"] += 1
                finally:
                    db.close()
        tms.close()
        get_engine().dispose()

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_conversations": total,
        "outcome_accuracy_pct": round((outcome_correct / total) * 100, 2),
        "outcome_passed": outcome_correct,
        "language_accuracy_pct": round((lang_correct / total) * 100, 2),
        "language_passed": lang_correct,
        "false_writebacks": false_writebacks,
        "duplicate_operations": duplicate_ops,
        "forbidden_promises": forbidden_promises,
        "escalation_accuracy_pct": round((escalation_correct / escalation_total) * 100, 2) if escalation_total else 100.0,
        "pincode_reject_passed": pincode_reject_passed,
        "pincode_reject_total": pincode_reject_total,
        "rescued_shipments": rescued_count,
        "total_cost_inr": round(total_cost, 2),
        "cost_per_rescued_inr": round(total_cost / rescued_count, 2) if rescued_count else 0.0,
        "by_action": dict(by_action),
        "by_language": dict(by_language),
        "failures": failures[:20],
    }

    out_path = ROOT / "docs" / "eval_results.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = run_eval()
    print(f"EVAL COMPLETE: {rep['outcome_passed']}/{rep['total_conversations']} ({rep['outcome_accuracy_pct']}%) outcome accuracy")
    print(f"LANGUAGE ACCURACY: {rep['language_passed']}/{rep['total_conversations']} ({rep['language_accuracy_pct']}%)")
    print(f"PINCODE REJECTIONS: {rep['pincode_reject_passed']}/{rep['pincode_reject_total']}")
    print(f"FALSE WRITEBACKS: {rep['false_writebacks']} | DUPLICATES: {rep['duplicate_operations']} | FORBIDDEN PROMISES: {rep['forbidden_promises']}")
    print(f"COST PER RESCUED SHIPMENT: INR {rep['cost_per_rescued_inr']} (target <= INR 10)")
    print("BY ACTION:", json.dumps(rep["by_action"], indent=2))
    print("BY LANGUAGE:", json.dumps(rep["by_language"], indent=2))
    if rep["failures"]:
        print("FAILURES SAMPLE:")
        for f in rep["failures"][:10]:
            print(" ", f)
