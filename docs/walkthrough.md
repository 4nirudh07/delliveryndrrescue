# Dellivery NDR Rescue — Walkthrough & Interview Prep

## 1. Live Demo Script (3 Scenarios)

1. **Unreachable → Rescheduled in Hinglish**
   - Open **Customer Chat** → launch *Unreachable (Rohan Verma · Hinglish)*.
   - Send: `Kal shaam ko bhej do` → agent validates the IST date (excluding Sundays) and asks to confirm.
   - Send: `Haan sahi hai` → agent executes `POST /v1/shipments/{awb}/reattempt` with a deterministic `Idempotency-Key`, verifies status, updates timeline, and increments **Rescued** on **Overview**.
2. **Address Issue in Tamil (with live bad pincode rejection)**
   - Launch *Address issue (Karthik Rajan · Tamil)*.
   - Send: `முகவரி தவறு. Plot 9, Lane 4, Shivaji Colony, SBI ATM அருகில், பின்கோடு 60002` → TMS pincode check rejects `60002` and re-asks.
   - Send: `மன்னிக்கவும், 600020` → validated serviceable, asks confirmation.
   - Send: `ஆம், சரி` → updates address in TMS and records `WriteIntent` in **Desk**.
3. **Refusal / "Not Ordered" → RTO**
   - Launch *Customer refused (Priya Nair · English)*.
   - Send: `I never ordered this. Cancel it.` → no pressure, logs `NOT_ORDERED_REPORTED` warning on the timeline, asks confirmation.
   - Send: `Yes, correct` → marks `RTO_CONFIRMED` in TMS.
4. **Per-Brand Policy & Voice Fallback**
   - Open **Brands** → toggle `prepaid` off for any brand (e.g. `Wakefit`) → prepaid requests for that brand are declined politely with COD re-attempt/return options and logged as `BRAND_POLICY_BLOCKED_PREPAID`.
   - Open any non-opted-out ticket in **Desk** → click **Voice call** → triggers multilingual outbound voice fallback (`simulated` locally, Twilio when credentials are set) and logs to the shipment timeline.

---

## 2. Role-Play: Explaining a Wrong Reschedule to Ritu (Head of Ops)

> *"Ritu, first — I own the miss and I'm sorry this disrupted the courier's run. Here is exactly what happened, how we contained it, and how we prevent a repeat:*
>
> 1. **What happened (traceability):** Every booking creates a persisted `WriteIntent` with a deterministic `Idempotency-Key`, the customer transcript, the extracted slot, and the timestamped `TimelineEvent`. I can pull the exact AWB and show whether the wrong date/slot came from (a) ambiguous relative date parsing (e.g. 'kal' across midnight IST), (b) a Sunday window conflict, or (c) a delayed operator override racing a customer reply.
> 2. **Immediate containment:** I check the shipment's live state via `GET /v1/shipments/{awb}`, cancel/re-slot the shipment once with ops approval, alert the hub supervisor so the courier isn't penalized for a duplicate run, and lock the thread under human takeover (`human_takeover=true`) so automation sends zero conflicting messages.
> 3. **Why it won't happen twice:** We do not retry uncertain writes blindly (we reconcile via `GET /v1/shipments/{awb}` first), every mutation requires explicit customer confirmation before hitting the TMS, IST date windows (`today..+3`, excluding Sundays) and pincode serviceability are enforced deterministically *outside* the LLM, and human takeover atomically disables auto-replies + cancels reminders.
> 4. **If it was a language ambiguity:** We add that exact phrasing straight into our 300-case eval harness as a regression test so we catch it before deploying the fix."*

---

## 3. Scoping Trade-Offs (5-Day Pilot)

| Built in 5 Days | Deferred (and Why) |
|---|---|
| Paginated polling + webhook ingestion (Karan noted webhooks drop events) | Production WhatsApp BSP / Meta template approvals (takes weeks outside engineering) |
| Deterministic NLU + optional PII-masked LLM fallback (₹1.57/rescue, 300/300 eval) | Mandatory live LLM on every turn (higher latency, cost, and hallucination risk) |
| Idempotent `WriteIntent` ledger + read-after-timeout reconciliation | Distributed Kafka/Temporal workflow cluster (over-engineered for 5-day pilot) |
| Per-brand policy (`tone`, `allowed_actions`, `allowed_languages`, `prepaid_enabled`, `voice_fallback_enabled`) | Brand self-serve admin portal & SSO |
| Pluggable `VoiceCallLog` fallback (`simulated` locally, Twilio-ready) | Live SIP trunking / Exotel telephony provisioning & IVR recording storage |
| SQLite local + PostgreSQL via `docker-compose.yml` | Multi-region HA database failover |

---

## 4. What to Measure in Week 1 of a Real Rollout

1. **Reliability & Safety Guardrails (check hourly on Day 1–2):**
   - Duplicate TMS write rate (**target: 0**)
   - Uncertain write reconciliation rate & time to resolve `UNCERTAIN` intents
   - `STOP` opt-out compliance (**100%**, zero messages/reminders/calls sent after opt-out)
   - PII leak audit on LLM & application logs (**0** raw phones/addresses)
   - Forbidden promise rate (**0** unauthorized discounts/refunds)
2. **Operational Velocity:**
   - First-contact latency after NDR timestamp (**target: < 30 min**)
   - Contact rate vs manual desk baseline (~35%)
   - Median resolution time (**target: < 2 hrs**)
   - Human escalation rate & desk queue backlog
3. **Business Outcomes (read out at Day 7 & Week 4):**
   - First re-attempt delivery success rate (**target: > 70%**)
   - Pilot cohort RTO rate vs control cohort (**31% → < 24%**)
   - Cost per rescued shipment (**target: ≤ ₹10**; current simulated run **₹1.57**)
   - Customer language mismatch / mid-conversation switch rate
