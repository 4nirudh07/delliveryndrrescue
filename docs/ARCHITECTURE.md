# Dellivery NDR Rescue — System Architecture

This document describes the implemented architecture, data model, safety boundaries, and reliability mechanisms of the Dellivery NDR Rescue platform.

---

## 1. High-Level Architecture

```mermaid
flowchart LR
    TMS["Dellivery TMS API\n(30 rpm, flaky 5xx)"]
    Ingest["Ingestion Service\ningestion.py"]
    Orch["Agent Orchestrator\norchestrator.py"]
    SM["State Machine\nstate_machine.py"]
    Lang["Language Detector\nlanguage.py"]
    NLU["NLU + Optional LLM\nnlu.py / llm_service.py"]
    Rules["Business Rules\nrules.py / brand_policy.py"]
    WB["Idempotent Write-Back\nwriteback.py"]
    Rem["Reminder Scheduler\nreminder_engine.py"]
    Voice["Voice Fallback\nvoice_service.py"]
    DB[("SQLite / PostgreSQL\nmodels.py")]
    API["FastAPI Routers\n/api/* & /api/eval/*"]
    UI["React Ops Console\n& WhatsApp Chat UI"]

    TMS -->|"GET /v1/ndr (paginated)\nPOST /api/tms/webhooks/ndr"| Ingest
    Ingest --> DB
    Orch <--> SM
    Orch --> Lang
    Orch --> NLU
    Orch --> Rules
    Rules -->|"GET /v1/pincodes/{pin}"| TMS
    Orch --> WB
    WB -->|"WriteIntent + Idempotency-Key\nGET /v1/shipments/{awb} reconcile"| TMS
    WB --> DB
    Orch --> Rem
    Rem -->|"1 reminder max"| DB
    Rem -->|"Escalate silent"| Voice
    API --> Orch
    API --> DB
    UI <-->|"/api/*"| API
```

The FastAPI backend serves both REST APIs and the compiled React SPA (`frontend/dist/`). For split deployments, the frontend reads `VITE_API_URL` while single-origin Docker/Render deployments serve everything from port `8000`.

---

## 2. Backend Module Boundaries

| Layer | File(s) | Responsibility |
|---|---|---|
| **TMS Client** | `backend/app/tms_client.py` | Bearer tenant auth, paginated `/v1/ndr` fetches, per-key sliding-window rate limiter (`30 req/min`), jittered exponential backoff for read 5xx/429s, timeouts, malformed JSON guard, and single-attempt writes raising `TmsUncertainWriteError` on lost responses. |
| **Ingestion** | `backend/app/ingestion.py` | Upserts `Shipment` + `NdrEvent` records from polling or webhooks; deduplicates on `ndr_id`. |
| **State Machine** | `backend/app/state_machine.py` | Enforces 12 explicit conversation states and legal transitions (`can_transition` / `assert_transition`). |
| **Multilingual Intelligence** | `backend/app/language.py`, `nlu.py`, `templates.py` | Detects `en`, `hi` (Devanagari), `hinglish` (Romanized Hindi), and `ta` (Tamil script & Romanized) with mid-conversation switching. Extracts structured intents and entities (dates/slots, address/landmark/pincode, prepaid, refusal, abuse, `STOP`, discount demands, off-topic). |
| **Optional LLM Adapter** | `backend/app/llm_service.py` | Provider-independent JSON extraction (`openai` / `gemini` when configured). Falls back cleanly to deterministic NLU when `LLM_PROVIDER=none` or on external errors. Always masks PII via `pii.py` before outbound calls. |
| **Rules & Brand Policies** | `backend/app/rules.py`, `brand_policy.py` | Deterministic IST date window (`today` to `+3`, excluding Sundays), valid slots (`morning`, `afternoon`, `evening`), live TMS pincode check, forbidden discount/refund promise guard, and per-brand tone / allowed actions / languages / prepaid / voice settings. |
| **Orchestrator** | `backend/app/orchestrator.py` | Coordinates the turn pipeline, confirmation gate, exclusive human takeover lock, cost accounting, timeline events, and write-back dispatch. |
| **Idempotent Write-Back** | `backend/app/writeback.py` | Computes deterministic `Idempotency-Key` (`sha256(awb:action_type:canonical_payload)`), persists `WriteIntent` before HTTP execution, prevents duplicate writes, and reconciles uncertain writes against `GET /v1/shipments/{awb}`. |
| **Reminder & Voice** | `backend/app/reminder_engine.py`, `voice_service.py` | DB-backed background sweep sending at most 1 reminder per silent conversation; escalates unanswered threads and triggers pluggable outbound voice fallback (`simulated` by default, Twilio REST when configured). |
| **Audit & Metrics** | `backend/app/audit.py`, `metrics.py`, `logging_utils.py` | Persists chronological `TimelineEvent` and scrubbed `AuditLog` entries; computes all KPIs directly from database tables. |

---

## 3. Conversation State Machine

```mermaid
stateDiagram-v2
    [*] --> INITIATED
    INITIATED --> CONTACTED
    CONTACTED --> AWAITING_CUSTOMER
    AWAITING_CUSTOMER --> COLLECTING_INFORMATION
    AWAITING_CUSTOMER --> AWAITING_CONFIRMATION
    AWAITING_CUSTOMER --> OPTED_OUT: STOP
    AWAITING_CUSTOMER --> CLOSED: Abuse
    COLLECTING_INFORMATION --> VALIDATING_INFORMATION
    VALIDATING_INFORMATION --> COLLECTING_INFORMATION: Invalid pincode / Sunday / missing field
    VALIDATING_INFORMATION --> AWAITING_CONFIRMATION: Validated
    AWAITING_CONFIRMATION --> WRITEBACK_PENDING: Customer confirms
    AWAITING_CONFIRMATION --> COLLECTING_INFORMATION: Customer corrects
    WRITEBACK_PENDING --> RESOLVED: Re-attempt / Address / Prepaid confirmed
    WRITEBACK_PENDING --> REFUSED: RTO confirmed
    WRITEBACK_PENDING --> ESCALATED: Uncertain or 4xx rejected
    AWAITING_CUSTOMER --> ESCALATED: No reply after 1 reminder
    ESCALATED --> RESOLVED: Operator closes
    RESOLVED --> [*]
    REFUSED --> [*]
    OPTED_OUT --> [*]
    CLOSED --> [*]
```

---

## 4. Idempotent Write-Back & Lost-Response Reconciliation

The TMS sandbox can drop an HTTP response after applying a write. Rather than retrying blindly:

```mermaid
sequenceDiagram
    participant Orch as Orchestrator
    participant WB as WriteBack Service
    participant DB as WriteIntent Table
    participant TMS as Dellivery TMS

    Orch->>WB: execute_idempotent_write(awb, action, payload)
    WB->>WB: idem_key = sha256(awb:action:canonical_payload)
    WB->>DB: Check existing WriteIntent(idem_key)
    alt Already CONFIRMED
        DB-->>WB: cached response
        WB-->>Orch: CONFIRMED (duplicate_prevented=true)
    else New intent
        WB->>DB: Insert WriteIntent(status=PENDING)
        WB->>TMS: POST /v1/shipments/{awb}/{action} + Idempotency-Key
        alt HTTP 200 OK
            WB->>DB: Update status=CONFIRMED
            WB-->>Orch: CONFIRMED
        else Timeout / Disconnect / 5xx
            WB->>DB: Update status=UNCERTAIN
            WB->>TMS: GET /v1/shipments/{awb}
            alt Mutation visible on TMS
                WB->>DB: Update status=CONFIRMED, reconciled=true
                WB-->>Orch: CONFIRMED (reconciled=true)
            else Not yet applied
                WB->>TMS: Retry ONCE with same Idempotency-Key
            end
        end
    end
```

---

## 5. Data Model

All state is persisted in SQLAlchemy (`SQLite` locally with WAL mode, `PostgreSQL` in production via `DATABASE_URL`):

- **`shipments`** — Current state per AWB (brand, masked phone, address, next attempt, payment mode/link, `opted_out`, `is_rescued`).
- **`ndr_events`** — Ingested TMS failure events deduplicated by unique `ndr_id`.
- **`conversations`** — Stateful thread linked to `awb`, `ndr_id`, `strategy`, `state`, `detected_language`, `outcome`, `pending_action_json`, `collected_data_json`, `human_takeover`, `cost_inr`, and tenant scope hash.
- **`messages`** — Ordered transcript (`agent` | `customer` | `human_operator` | `system`).
- **`write_intents`** — Unique `idempotency_key`, `status`, `attempts`, `reconciled`, and raw TMS outcome payload.
- **`reminder_jobs`** — One row per conversation (`conversation_id` unique) guaranteeing at most one follow-up reminder.
- **`timeline_events`** — Chronological per-AWB operational history.
- **`audit_logs`** — PII-scrubbed audit trail for system, safety, and operator actions.
- **`brand_configs`** — Per-brand `tone`, `allowed_actions_json`, `allowed_languages_json`, `prepaid_enabled`, `reminder_delay_minutes`, and `voice_fallback_enabled`.
- **`voice_call_logs`** — Masked outbound call records and multilingual scripts for non-responsive escalations.

---

## 6. Security, Privacy & Guardrails

1. **PII Masking (`pii.py`):** Phone numbers and emails are stripped before any external LLM prompt; raw phone numbers are never stored in `shipments` (only masked `******3210`).
2. **Structured Log Scrubbing (`logging_utils.py`):** JSON formatter automatically redacts API keys (`tms_*`, `Bearer *`), phone numbers, emails, and sensitive dictionary keys (`line1`, `address`, `phone`, `tms_api_key`).
3. **Deterministic Authority:** The LLM never invokes TMS endpoints directly. Every write passes through `rules.py`, `brand_policy.py`, and explicit customer confirmation (except immediate `STOP` opt-out).
4. **Opt-Out Enforcement:** `STOP` persists `opted_out=true`, calls `POST /v1/shipments/{awb}/opt-out`, cancels pending reminders, blocks voice fallback, and silences all future replies.
5. **Promise Guardrail:** Output check in `orchestrator.py` blocks refund, discount, or free-delivery commitments.
6. **Exclusive Human Takeover:** Setting `human_takeover=true` atomically pauses bot replies and cancels scheduled reminders so human and automated responses never collide.

---

## 7. API Surface

| Group | Endpoints |
|---|---|
| **Health** | `GET /api/health` |
| **Mandatory Eval** *(env-gated)* | `POST /api/eval/conversations`, `POST /api/eval/conversations/{id}/messages` |
| **Dashboard & Shipments** | `GET /api/dashboard/overview`, `GET /api/shipments`, `GET /api/shipments/{awb}`, `GET /api/audit-logs` |
| **Conversations & Takeover** | `GET /api/conversations`, `POST /api/conversations/start`, `GET /api/conversations/{id}`, `POST /api/conversations/{id}/messages`, `POST /api/conversations/{id}/takeover`, `POST /api/conversations/{id}/human-message`, `POST /api/conversations/{id}/resume`, `POST /api/conversations/{id}/resolve` |
| **TMS Operations** | `POST /api/tms/sync`, `POST /api/tms/sandbox/ndr`, `GET /api/tms/pincodes/{pincode}`, `POST /api/tms/webhooks/ndr`, `POST /api/tms/write-intents/reconcile`, `POST /api/tms/reminders/process` |
| **Brand Configs** | `GET /api/brands`, `GET /api/brands/{brand}`, `PUT /api/brands/{brand}` |
| **Voice Fallback** | `GET /api/voice/calls`, `POST /api/voice/trigger/{conversation_id}` |
| **QA Harness** | `GET /api/eval-harness/results` |

---

## 8. Deployment Topology

- **Single-service (Docker / Render):** `Dockerfile` runs a two-stage build (`node:20-alpine` → `python:3.13-slim`), serving FastAPI + compiled React SPA on port `8000`. Configured via `render.yaml`.
- **Multi-service (Docker Compose):** Adds PostgreSQL 16 (`DATABASE_URL` switched via env) with healthcheck.
- **Split Hosting (Netlify + Render):** Set `VITE_API_URL` on Netlify pointing to the Render service URL, with `CORS_ORIGINS` allowing the Netlify domain.

Future channel adapters (WhatsApp Business Cloud API, Twilio WhatsApp, Telegram) only need a thin webhook route calling `start_conversation()` and `process_customer_message()` — no changes to the orchestrator, rules, or write-back layers.
