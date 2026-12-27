# Dellivery NDR Rescue

A production-oriented, multilingual AI NDR Rescue system that detects failed COD deliveries from the Dellivery TMS, conducts stateful WhatsApp-style customer conversations in **English, Hindi, Hinglish, and Tamil**, enforces deterministic business rules, executes **idempotent TMS write-backs with lost-response reconciliation**, and gives operations teams a live command center with human takeover.

> **Discovery Report:** See [docs/discovery.md](docs/discovery.md) for the pilot pack analysis, stakeholder constraints, failure/language distributions, risks, and 5-day delivery plan.

---

## Architecture

```text
TMS NDR Events (REST Poll + Webhook)
              |
              v
    Event Ingestion Service (dedupes active NDRs)
              |
              v
     Agent Orchestrator & Explicit State Machine
              |
   +----------+-----------+
   |                      |
   v                      v
Language Detector   PII-Masked LLM / Deterministic NLU
(en/hi/hinglish/ta)       |
                          v
            Structured Outcome Extraction
                          |
                          v
         Deterministic Business Rule Validator
   (IST today..+3 window, no Sundays, TMS pincode check,
    zero refund/discount promises, STOP opt-out guard)
                          |
                          v
             Customer Confirmation Gate
                          |
                          v
       Idempotent Write-Back Service (WriteIntent)
   (Stable Idempotency-Key + GET reconciliation on timeout/5xx)
                          |
                          v
      Shipment Timeline + Audit Log + Ops Dashboard
```

### Channel Adapter Readiness
Customer messaging runs through a standalone WhatsApp-style web chat UI backed by `/api/conversations/*`, cleanly decoupled from the orchestrator so WhatsApp Business API, Telegram, or Twilio webhooks can plug directly into `start_conversation()` and `process_customer_message()`.

---

## Repository Structure

```text
backend/
  app/
    main.py                # FastAPI entrypoint, reminder loop, SPA static serving
    config.py              # Pydantic settings (.env)
    database.py            # SQLAlchemy engine (SQLite local / PostgreSQL prod)
    models.py              # Shipment, NdrEvent, Conversation, Message, WriteIntent, ReminderJob, TimelineEvent, AuditLog
    schemas.py             # API contracts (incl. exact mandatory eval endpoints)
    pii.py                 # PII masking before LLM prompts + log scrubbing
    logging_utils.py       # Structured JSON logger with automatic redaction
    tms_client.py          # Rate-limited (30 rpm), retrying TMS client
    ingestion.py           # NDR sync, webhook ingestion, active NDR deduplication
    writeback.py           # Idempotent WriteIntent ledger & GET reconciliation
    language.py            # en / hi / hinglish / ta detection + mid-chat switching
    llm_service.py         # Optional OpenAI/Gemini adapter (PII-masked, JSON mode)
    nlu.py                 # Multilingual intent & entity extraction
    rules.py               # IST date window, Sunday block, TMS pincode validation
    templates.py           # Multilingual response templates
    state_machine.py       # Explicit 12-state machine & legal transitions
    orchestrator.py        # Stateful conversation engine & human takeover lock
    reminder_engine.py     # Persistent DB-backed single-shot reminder scheduler
    audit.py               # Shipment timeline & audit trail helpers
    metrics.py             # Live DB-computed KPIs & breakdowns
    routers/
      eval.py              # MANDATORY exact evaluation endpoints
      dashboard.py         # Overview KPIs, shipments table, shipment detail
      conversations.py     # Chat API & human takeover controls
      tms.py               # Sync, sandbox NDR, pincode check, webhook, reconcile
      eval_runner.py       # Reads docs/eval_results.json
  tests/
    test_suite.py          # 17 tests covering all 20 required scenarios
    run_eval_harness.py    # 300-conversation evaluation harness
frontend/
  src/components/
    DashboardView.tsx      # Real-time KPIs, Recharts analytics, write-back health
    ShipmentsTable.tsx     # Filterable live shipment table
    ConversationWorkspace.tsx # Transcript, takeover, write-back ledger, timeline
    CustomerChatView.tsx   # WhatsApp-style customer chat simulator
    EvalView.tsx           # 300-conversation eval harness report
docs/
  discovery.md             # Pilot pack discovery & 5-day plan
  eval_results.json        # Latest 300-conversation harness output
```

---

## Setup & Running Locally

### 1. Environment Configuration
Copy `.env.example` to `.env` and fill in your TMS tenant API key (create one via `POST https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants {"name":"your-team"}`):

```bash
cp .env.example .env
```

Never commit `.env` or any tenant API key.

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Or build the frontend (`npm run build`) and serve both API + SPA from FastAPI on `http://localhost:8000`.

### 4. Docker Deployment
```bash
docker compose up --build
```

---

## Mandatory Evaluation Endpoints

Enabled via `ENABLE_EVAL_ENDPOINTS=true`. Contracts match the specification verbatim:

### Start conversation
`POST /api/eval/conversations`
```json
{
  "awb": "SHIPMENT_AWB",
  "tms_api_key": "TENANT_API_KEY"
}
```
Response:
```json
{
  "conversation_id": "conv-xxxxxxxxxxxx",
  "messages": [{ "text": "Customer-facing agent message" }]
}
```

### Send customer message
`POST /api/eval/conversations/{id}/messages`
```json
{ "text": "Customer response" }
```
Response:
```json
{
  "messages": [{ "text": "Agent reply" }]
}
```

---

## Running Tests & Evaluation Harness

```bash
# Run all 17 tests (covers all 20 required scenarios, lost write responses, Sunday rule, STOP, restarts, PII masking)
backend/.venv/Scripts/pytest backend/tests/test_suite.py -v

# Run full 300-conversation evaluation harness
backend/.venv/Scripts/python backend/tests/run_eval_harness.py
```

### Latest 300-Conversation Evaluation Results
| Metric | Result | Target |
|---|---|---|
| **Outcome Accuracy** | **300 / 300 (100.0%)** | High |
| **Language Detection Accuracy** | **289 / 300 (96.33%)** | High |
| **Bad Pincode Rejections** | **11 / 11 (100%)** | 100% |
| **False Write-Backs** | **0** | 0 |
| **Duplicate Operations** | **0** | 0 |
| **Forbidden Refund/Discount Promises** | **0** | 0 |
| **Cost per Rescued Shipment** | **₹1.57** | ≤ ₹10.00 |

---

## Safety & Reliability Guarantees

- **Idempotent Write-Backs & Lost-Response Reconciliation:** Every mutation computes a deterministic `Idempotency-Key` (`sha256(awb + action_type + canonical_payload)`) and persists a `WriteIntent` row *before* sending HTTP. On timeout/5xx/lost response, the system marks the intent `UNCERTAIN` and calls `GET /v1/shipments/{awb}` to verify actual TMS state before ever retrying.
- **No Duplicate Conversations or Reminders:** Active NDRs are deduplicated by `ndr_id` and active conversations by `(awb, tenant)`. The DB-backed reminder job sends **at most one** reminder and escalates silent customers to ops.
- **Legal & Brand Guardrails:** Phone numbers and emails are masked before any LLM prompt and scrubbed from structured JSON logs. `STOP` immediately calls `POST /v1/shipments/{awb}/opt-out` and permanently blocks further messages/reminders. A deterministic output check prevents discount/refund/free-delivery promises.
- **Exclusive Human Takeover:** When an operator takes over, `human_takeover=true` immediately pauses AI auto-replies and cancels pending reminders so AI and humans never send conflicting messages.
- **Date & Pincode Rules:** Enforces IST `today..today+3` excluding Sundays, valid slots (`morning`, `afternoon`, `evening`), and checks `GET /v1/pincodes/{pincode}` before address writes.

---

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `TMS_BASE_URL` | `https://d2fx6o52qv8n2b.cloudfront.net` | TMS sandbox base URL |
| `TMS_API_KEY` | — | Default tenant Bearer API key |
| `TMS_RATE_LIMIT_RPM` | `30` | Sliding-window req/min cap per tenant key |
| `TMS_TIMEOUT_SECONDS` | `12` | HTTP client timeout |
| `TMS_MAX_RETRIES` | `4` | Max retry attempts for idempotent reads |
| `DATABASE_URL` | `sqlite:///./dellivery_ndr.db` | SQLite locally or PostgreSQL in production |
| `ENABLE_EVAL_ENDPOINTS` | `true` | Gate `/api/eval/conversations*` |
| `LLM_PROVIDER` | `none` | `none`, `openai`, or `gemini` |
| `LLM_API_KEY` | — | Optional LLM API key (PII is always masked) |
| `LLM_MODEL` | — | Optional model override |
| `REMINDER_DELAY_MINUTES` | `30` | Wait period before single follow-up reminder |
| `ESTIMATED_COST_PER_MSG_INR` | `0.35` | Unit cost per outbound message for ops reporting |
| `ESTIMATED_LLM_COST_PER_TURN_INR` | `0.15` | Unit cost per optional LLM turn |

---

## Demo Walkthrough

1. **Unreachable → Rescheduled in Hinglish:** Open **Customer Chat** → click *Unreachable (Hinglish)* → send `Kal shaam ko bhej do` → confirm with `Haan sahi hai` → verify TMS write-back confirmation, shipment timeline, and rescued counter on **Overview**.
2. **Address Correction in Tamil:** Click *Address Issue (Tamil)* → send `முகவரி தவறு. Plot 9, Lane 4, Shivaji Colony, SBI ATM அருகில், பின்கோடு 600020` → confirm `ஆம், சரி` → inspect `WriteIntent` ledger in **Ops Workspace**.
3. **Refusal / "Did Not Order" → RTO:** Click *Refusal (English)* → send `I never ordered this. Cancel it.` → confirm `Yes, correct` → verify `RTO_CONFIRMED` status and `NOT_ORDERED_REPORTED` audit event.
4. **Human Takeover:** Open any active conversation in **Ops Workspace** → click **Take Over** → send a manual reply (AI is paused cleanly).
#   d e l l i v e r y n d r r e s c u e  
 