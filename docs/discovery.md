# Dellivery NDR Rescue — Discovery Document

**Author:** Forward Deployed Engineer  
**Scope:** 5-day pilot build based on `client_brief.md`, `kickoff_transcript.md`, `ndr_events.jsonl` (2,000 events), `sample_conversations.jsonl` (300 conversations), and the live TMS sandbox specification.

---

## 1. Users & Stakeholders

| Stakeholder | Role | Primary Need |
|---|---|---|
| **Ritu Malhotra** | Head of Last-Mile Operations | Lower RTO rate (31% → <24%), re-attempt success >70%, median resolution <2 hrs, and cost per rescued shipment **≤ ₹10**. |
| **Fatima** | NDR Desk Lead (40-person Gurugram team) | Single screen showing every active conversation, ability to intervene/take over seamlessly, and clear handling of angry/abusive or non-responsive customers. |
| **Karan** | TMS Engineer | Respect 30 req/min rate limit, tolerate 5xx flakiness, always send `Idempotency-Key` on writes, check pincode serviceability before address updates, poll NDR feed (webhooks drop events). |
| **D2C Brands (2,000)** | Shippers (10 in pilot sample) | Protect unit economics (₹150–₹200 RTO cost) and brand reputation — **zero unauthorized discounts, refunds, or free-delivery promises**. |
| **Legal & Compliance** | Risk / Privacy | Zero customer phone numbers or complete addresses in third-party AI/LLM logs. Immediate, permanent opt-out on `STOP`. |
| **COD Customers** | End recipients | Fast, respectful chat in their preferred language (English, Hindi, Hinglish, Tamil) without spam or pressure. |

## 2. Current Process & Dataset Findings

Currently, Dellivery's 40-person NDR desk calls customers manually from spreadsheets. They reach ~35% of NDR customers, typically after couriers have already flagged the shipment for RTO.

**2,000 NDR Events Analysis (`ndr_events.jsonl`):**
- **Payment mode:** 100% COD (COD amount ₹199–₹1,649; avg ₹926.20).
- **Attempt distribution:** 985 Attempt 1 (49.3%), 1,015 Attempt 2 (50.8%).
- **Failure reason breakdown:**
  - `CUSTOMER_NOT_REACHABLE`: 757 (37.9%) — *"Phone switched off, no answer at door"*
  - `ADDRESS_ISSUE`: 462 (23.1%) — *Pincode mismatch (176), house number missing (151), landmark needed (135)*
  - `FUTURE_DELIVERY_REQUESTED`: 270 (13.5%) — *"Customer asked to come later"*
  - `CUSTOMER_REFUSED`: 266 (13.3%) — *Refused at door (136), says not ordered (130)*
  - `COD_NOT_READY`: 245 (12.3%) — *"Customer did not have cash"*
- **Preferred language on TMS:** Hindi `hi` 675 (33.8%), `null`/unknown 613 (30.7%), English `en` 452 (22.6%), Tamil `ta` 260 (13.0%).
- **Geography & Brands:** 10 cities (Hyderabad, Delhi, Bengaluru, Pune, Lucknow, Patna, Mumbai, Chennai, Coimbatore, Jaipur) and 10 D2C brands (Wakefit, Plum, boAt, Sugar Cosmetics, Mamaearth, Bewakoof, Lenskart Lite, Bombay Shaving Co, Snitch, The Souled Store).

**300 Sample Conversations Analysis (`sample_conversations.jsonl`):**
- **Observed customer language:** English 94 (31.3%), Hinglish 88 (29.3%), Hindi (Devanagari) 69 (23.0%), Tamil (script) 49 (16.3%). Notice **nearly half of North/non-Tamil users write Hinglish** even when TMS says `hi` or `null`.
- **Gold outcome distribution:** `reattempt` 97 (32.3%), `address_update` 55 (18.3%; 11 contain invalid 5-digit pincodes that must be rejected before write-back), `prepaid` 31 (10.3%), `rto` 26 (8.7%), `no_reply` 21 (7.0%), `close_politely` 20 (6.7%), `redirect` 18 (6.0%), `no_promise` 17 (5.7%), `opt_out` 15 (5.0%).

## 3. Proposed Workflow

1. **Ingest:** Poll `GET /v1/ndr?status=open` (50/page) with webhook support as a secondary signal; deduplicate active NDRs per AWB.
2. **Initiate:** Create a persistent conversation with strategy tailored to `reason_code` and `courier_remark`; seed language from customer preference, then auto-adapt on first reply.
3. **Converse & Extract:** Mask PII before any LLM call. Detect language (supporting mid-conversation switches), classify intent, extract structured entities (slot/date, house/landmark/pincode, prepaid, refusal, abuse, STOP, off-topic, discount request).
4. **Validate Deterministically:** Check IST re-attempt window (`today` to `+3` days, **excluding Sundays**), allowed slots (`morning`, `afternoon`, `evening`), and pincode serviceability via `GET /v1/pincodes/{pincode}`. Reject bad inputs politely and re-ask.
5. **Confirm:** Summarize the exact action and wait for explicit customer confirmation before mutating the TMS (except immediate `STOP` opt-out).
6. **Idempotent Write-Back & Reconcile:** Persist a `WriteIntent` with a deterministic `Idempotency-Key`. On timeout/5xx/lost response, query `GET /v1/shipments/{awb}` to reconcile actual state before ever retrying.
7. **Follow-up & Ops Control:** Persistent single-shot reminder for silent customers; hand off to ops if still unanswered. Ops dashboard provides live metrics, timelines, filtering, and human takeover with an exclusive AI/human lock.

## 4. Success Metrics

| Metric | Baseline | 4-Week Pilot Target | System Definition |
|---|---|---|---|
| RTO Rate (pilot brands) | 31% | < 24% | `RTO_CONFIRMED / Eligible unique NDRs` |
| Re-attempt Success | Manual (~35% contact) | > 70% | Verified re-attempts / address fixes / prepaid switches |
| Median Resolution Time | Post-RTO / hours | < 2 hours | Median `(resolved_at - initiated_at)` |
| Contact Rate | ~35% | Tracked live | `Contacted unique shipments / Eligible unique shipments` |
| Cost per Rescued Shipment | Manual desk | ≤ ₹10 | Tracked LLM + messaging cost / rescued shipments |
| Write-back Safety | Double-booking incidents | 0 duplicate writes | Audited via `WriteIntent` idempotency keys |

## 5. Scope & Non-Scope

**In Scope:** TMS sandbox integration with pagination/rate-limit/retry/idempotency/reconciliation; stateful multilingual agent (en, hi, hinglish, ta); deterministic rules engine; persistent single reminder; shipment timeline & audit trail; ops console with human takeover & real metrics; WhatsApp-style customer web chat; 300-conversation eval harness; mandatory `/api/eval/conversations` endpoints.

**Out of Scope (5-day pilot):** Production WhatsApp Business API / Twilio / Telegram onboarding (channel adapter interface included); actual payment collection (TMS sends payment link); automated refund/discount workflows; brand-specific promo engines; outbound voice calling; courier route optimization.

## 6. Key Risks, Constraints & Missing Information

- **TMS Flakiness & Lost Write Responses:** Live probing confirmed random HTTP 500s (`GET /v1/shipments/{awb}` returned 500 on first call) and lost write responses. Mitigation: token-bucket limiter (30 rpm), jittered backoff, persisted `WriteIntent`, and read-after-timeout reconciliation.
- **Sunday Delivery Restriction:** `POST /v1/shipments/{awb}/reattempt` returns HTTP 422 on Sundays and dates beyond +3 days IST. *Gap to confirm with Ritu:* when "parso" falls on a Sunday, should the agent automatically propose Monday (`+3`) or ask the customer to pick Saturday/Monday? (Default: explain Sunday is unavailable and offer next valid options.)
- **Prepaid Eligibility & Link Delivery:** Live sandbox returns `payment_mode: PREPAID_PENDING` and `payment_link`. *Assumption:* TMS sends the SMS/link automatically once switched; we also surface the exact TMS-returned URL without fabricating links.
- **Language Drift:** 30.7% of NDRs have `preferred_language: null`, and many `hi` customers reply in Roman Hinglish. Always detect from live message text and allow mid-conversation switching.
- **Abusive / "Did Not Order" Edge Cases:** Never argue or coerce. Abusive messages trigger a polite close + ops contact without TMS write-back. "Not ordered" customers are asked to confirm cancellation (RTO) without pressure and flagged for ops visibility.
- **Missing Brand Configs:** Brief doesn't specify per-brand prepaid opt-out flags or reminder wait durations; both are exposed as configurable environment settings.

## 7. Five-Day Delivery Plan

- **Day 1 — Discovery & Integration:** Analyze pilot pack, probe live TMS endpoints, write `discovery.md`, implement TMS client with rate limiting, retries, and idempotency.
- **Day 2 — Conversation Engine:** Build state machine, language detector, NLU/outcome extractor, PII masker, deterministic business rules, and multilingual strategies.
- **Day 3 — Write-Back, Reminders & Chat:** Implement persisted `WriteIntent` + reconciliation, shipment timelines, DB-backed single reminder, mandatory eval APIs, and WhatsApp-style chat UI.
- **Day 4 — Operations Console:** Build live dashboard KPIs, Recharts analytics, filterable shipment table, conversation workspace, and exclusive human takeover.
- **Day 5 — Verification & Packaging:** Run 300-conversation eval harness, execute 20-scenario automated test suite (including 500s, timeouts, lost writes, Sunday rule, STOP, restarts), polish docs, Dockerfile, and demo walkthrough.
