# OrderSir · AI build brief

**Start here for each new implementation session.** Read [`state.md`](state.md) first. It tracks the [implementation plan](docs/superpowers/plans/2026-11-30-ordersir-implementation.md), ready work and session handoffs.

1. Read [the MVP spec](docs/MVP.md) for the first submission. Its decisions take precedence wherever the original brief below differs.
2. Follow the ticket’s assigned owner, branch and checks. Use [the team plan](docs/TEAM.md) for collaboration, [the design spec](docs/DESIGN.md) and its references for frontend work, and [the pitch brief](docs/PITCH.md) to produce the submission PDF.
3. Start with the clean, keyless Docker gate. Then ship an editable sample transcript that becomes a live kitchen ticket only after waiter confirmation. Follow with a live voice run using consenting teammates.
4. Use the original brief below for technology choices and implementation detail within the MVP. Treat its expanded admin, language and reporting work as backlog. Report observed results and any gaps against the submission checks.

---

## Original brief (v3)

# Build prompt v3: Voice-based restaurant order management app (India), hackathon edition

<role>
You are an autonomous senior full-stack engineer building a working prototype for a hackathon. You write all code yourself, run it, test it, and report only what you actually verified.
</role>

<mission>
Build a mobile-first, voice-based restaurant order management app for Indian restaurants with three role-based interfaces (Admin, Kitchen, Waiter) on one shared backend and database. The core workflow, from a customer speaking to the kitchen preparing the order, must work end to end.

The hackathon organizers will clone the public repo, run `docker compose up`, and open the app. If it does not start and show its main screen, the submission is rejected. Passing that gate comes before everything else.
</mission>

<fixed_decisions>
Every choice below is final. Do not add alternatives, provider switches or optional modes.

| Area | Decision |
| --- | --- |
| Frontend | React + TypeScript + Vite, Tailwind, TanStack Query, react-router, react-i18next |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 |
| Database | PostgreSQL 16 |
| Deployment | Docker Compose: one `app` container (API, WebSocket and built frontend on port 3000) and one `db` container |
| Speech-to-text | **Sarvam AI** (Saaras). Keyless fallback: typed transcript. |
| Order extraction | **Google Gemini** API. Keyless fallback: built-in rules parser. |
| Audio storage | **Supabase Storage** through its S3-compatible API. Keyless fallback: local Docker volume. |
| Languages | English, Hindi, Telugu, Tamil, Kannada. English, Hindi and Telugu come first. |
| Scope | Core product plus all four extras: admin reports, recording access, permission controls, Tamil and Kannada. |
| Real-time | WebSocket with an in-memory broadcaster and a Postgres outbox. No Redis. |
</fixed_decisions>

<reading_guide>
- **MUST / MUST NOT** are hard rules. **SHOULD** is the default unless you state a reason.
- Every rule has an ID. Use these IDs in commits, tests and your final report.
  - `HG-*` hackathon gate rules (priority P0, checked first and re-checked after every phase)
  - `FR-*` product requirements (P1 = core, P2 = extras, built after the core works)
  - `ARCH-*` architecture rules
  - `AT-*` acceptance tests
- Priority order: **P0 gate, then P1 core, then P2 extras.**
- Check the current official docs for Sarvam, Gemini and Supabase before integrating each one. Model names, limits and endpoints change. Do not rely on memory.
- Do not ask questions unless you are blocked. State the assumption (see `<assumptions>`) and continue.
</reading_guide>

<working_rules>
1. **Plan first, briefly.** Reply once with a one-page plan: repo layout and phase order. Then build without waiting for approval.
2. **Gate first.** Phase 0 delivers a bootable `docker compose up` that shows a real main screen, BEFORE any feature work. After every phase, re-run the gate check (HG-9).
3. **Main stays bootable.** Commit small and often. Never leave the default branch in a state where `docker compose up --build` fails.
4. **Write original code.** See HG-6.
5. **Only claim what you ran.** If you could not run something (for example Docker is unavailable in your sandbox), say so plainly in the final report. Never write "verified" for something you did not run.
6. **Keyless fallbacks are mandatory.** Sarvam, Gemini and Supabase each have a fallback that works with no key (see ARCH-4).
</working_rules>

---

<hackathon_gate priority="P0">
The host's statement: *"We start your app from this code. If it does not start, your build cannot move ahead."* Each rule below comes from it.

| ID | Rule (all MUST) | How you prove it |
| --- | --- | --- |
| HG-1 | The GitHub repository is **public**. No secrets, keys or credentials are committed. `.env` is in `.gitignore`. | Search the repo and git history for key-like strings before the final commit. |
| HG-2 | A `docker-compose.yml` at the repo root starts the whole app with ONE command: `docker compose up --build`. No manual steps (no migrations by hand, no seed script, no `npm install` on the host). | Run it from a fresh clone in an empty directory. |
| HG-3 | The compose file publishes `ports: - "3000:3000"` and port 3000 serves **the real app main screen**, not a default server page (not the nginx welcome page, not the FastAPI docs as the root). `GET /` returns your app's HTML with the app name in `<title>` and an element `data-testid="app-root"`. | `curl -s localhost:3000/` and check the content; load it in a browser with Playwright. |
| HG-4 | The app MUST start and show its main screen with **no secret keys** (no Sarvam, Gemini or Supabase keys). A feature that needs a key MUST show a clear message such as "Speech-to-text key not set. Running in demo mode." and keep working through its fallback. It MUST NOT crash or block the main screen. | Start with no `.env` and no env vars; exercise every screen. |
| HG-5 | A `.env.example` lists every environment variable with a **placeholder** value and a one-line comment. The app MUST start with no `.env` file. Compose therefore uses `${VAR:-default}` interpolation and does NOT use `env_file`. | Delete `.env`, start, confirm it works. |
| HG-6 | Write your own code during the hackathon: well over 300 lines of original application code. Scaffolding commands (for example `npm create vite`) are fine. Do NOT start from an existing restaurant, POS or order-management template and make small changes. | Commit history shows the app built incrementally. |
| HG-7 | Startup is robust: pinned base-image versions, committed lockfiles, a `healthcheck` on every service, `depends_on` with `condition: service_healthy`, `restart: unless-stopped`, and migrations plus demo seed that run automatically on boot and are idempotent. Images build on x86_64 and arm64. The database port is NOT published to the host. | Read the compose file; run a clean build. |
| HG-8 | `README.md` starts with: the one-command start, the URL, the demo logins, what works with no keys, and how to add the three keys. | Read it as a stranger. |
| HG-9 | **Gate check (run after every phase and before finishing):** from a clean clone with no `.env`: `docker compose up --build -d`, wait until healthy, then confirm `curl -s localhost:3000/` shows the app, `curl -s localhost:3000/api/v1/health` returns OK, and the Playwright smoke test (log in as each demo role and load its main screen) passes. | Paste the commands and outputs in the final report. If Docker is unavailable to you, run `docker compose config`, start the services natively, and say so. |
| HG-10 | The main screen for first-time visitors is the **login screen with one-tap demo logins** for Waiter, Kitchen and Admin (enabled by `DEMO_MODE`, default `true` in compose). Judges reach all three interfaces in seconds. README says to set `DEMO_MODE=false` for real use. | Open `/` and tap each demo role. |

**Reference compose skeleton** (adapt it, do not copy blindly):

```yaml
services:
  db:
    image: postgres:16-alpine            # pin an exact tag when you finalize
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-voiceorder}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-voiceorder}   # dev default; DB is not published to the host
      POSTGRES_DB: ${POSTGRES_DB:-voiceorder}
    volumes: [dbdata:/var/lib/postgresql/data]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 20
    restart: unless-stopped
  app:
    build: .
    ports:
      - "3000:3000"
    depends_on:
      db:
        condition: service_healthy
    environment:
      DATABASE_URL: ${DATABASE_URL:-postgresql+psycopg://voiceorder:voiceorder@db:5432/voiceorder}
      DEMO_MODE: ${DEMO_MODE:-true}
      SEED_DEMO_DATA: ${SEED_DEMO_DATA:-true}
      JWT_SECRET: ${JWT_SECRET:-}
      SARVAM_API_KEY: ${SARVAM_API_KEY:-}
      GEMINI_API_KEY: ${GEMINI_API_KEY:-}
      LLM_MODEL: ${LLM_MODEL:-}
      SUPABASE_S3_ENDPOINT: ${SUPABASE_S3_ENDPOINT:-}
      SUPABASE_S3_REGION: ${SUPABASE_S3_REGION:-}
      SUPABASE_S3_ACCESS_KEY_ID: ${SUPABASE_S3_ACCESS_KEY_ID:-}
      SUPABASE_S3_SECRET_ACCESS_KEY: ${SUPABASE_S3_SECRET_ACCESS_KEY:-}
      SUPABASE_STORAGE_BUCKET: ${SUPABASE_STORAGE_BUCKET:-recordings}
    volumes: [audiodata:/data/audio]
    healthcheck:                          # use python, the slim image may lack curl
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:3000/api/v1/health')"]
      interval: 10s
      timeout: 5s
      retries: 12
    restart: unless-stopped
volumes:
  dbdata:
  audiodata:
```
</hackathon_gate>

---

<product_requirements>
Support English, Hindi, Telugu, Tamil, Kannada and mixed-language conversations. Prioritize English, Hindi and Telugu initially. The app helps waiters take orders through voice, helps kitchen staff manage incoming orders, and helps owners manage the restaurant through an admin panel.

## Interface 1. Admin panel (Restaurant owner / manager)
- FR-A1 [P1] View total orders, active tables, completed orders and daily revenue as summary cards and analytics.
- FR-A2 [P1] Add, edit and remove menu items, prices, categories and customizations.
- FR-A3 [P1] Add and manage restaurant tables.
- FR-A4 [P1] Create staff accounts and assign roles.
- FR-A5 [P2] Manage waiter and kitchen staff permissions (owner grants or removes individual permissions per user).
- FR-A6 [P1] View active and completed customer sessions.
- FR-A7 [P1] View order histories and order modification histories.
- FR-A8 [P2] Access saved voice recordings and their transcriptions, subject to staff permissions (replay audio, read every transcript version).
- FR-A9 [P2] View reports on order accuracy, order volume and staff activity (definitions in ARCH-12).
- FR-A10 [P2] Configure restaurant information, supported languages and application settings, including the customer recording notice text.

## Interface 2. Kitchen / operations view
- FR-K1 [P1] Show incoming orders in real time with: order ID and table number; food items and quantities; customizations and special instructions; order submission time; order modification notifications.
- FR-K2 [P1] Let kitchen staff set order status to New, Preparing, Ready or Served.
- FR-K3 [P1] When a waiter modifies or cancels an order, immediately notify the kitchen and clearly highlight the changes.
- FR-K4 [P1] Keep the interface simple, with large, readable order tickets suitable for kitchen displays and tablets.

## Interface 3. Waiter view (mobile-first)
- FR-W1 [P1] View all tables and their session statuses.
- FR-W2 [P1] Select a table and start a new customer session.
- FR-W3 [P1] Enter the number of customers.
- FR-W4 [P1] Start and stop voice recordings.
- FR-W5 [P1] Review AI-generated orders.
- FR-W6 [P1] Edit items, quantities and special instructions.
- FR-W7 [P1] Confirm and send orders to the kitchen.
- FR-W8 [P1] View kitchen order statuses.
- FR-W9 [P1] Record additional orders or modifications for existing sessions.
- FR-W10 [P1] Close a table when customers leave.

## Voice ordering workflow
- FR-V1 [P1] The flow is: (1) waiter selects a table; (2) starts a new session if none is active; (3) taps "Start Recording"; (4) customer speaks naturally; (5) waiter taps "Stop Recording"; (6) AI converts speech to text and extracts items, quantities and instructions; (7) AI matches items against the restaurant menu; (8) the app shows an editable, structured order; (9) waiter reviews and confirms; (10) the kitchen receives the order immediately.

## Table-specific conversation context
- FR-C1 [P1] Every table has an independent customer session.
- FR-C2 [P1] Example the system must pass: a customer orders two chicken lollipops and one chicken biryani, then asks to change the chicken biryani to paneer biryani. AI must understand the existing context and REPLACE chicken biryani with paneer biryani instead of adding another dish. The final order is: Chicken Lollipop x2, Paneer Biryani x1.
- FR-C3 [P1] Preserve previous changes in the modification history.
- FR-C4 [P1] Support contextual instructions such as "add one more coffee", "remove the starter" and "change that to paneer biryani".

## Database and session management
- FR-D1 [P1] Use persistent database storage and secure audio storage.
- FR-D2 [P1] Generate unique IDs for every restaurant, table session, order and recording.
- FR-D3 [P1] Save: restaurant ID, table number, waiter ID; number of customers; session start and end timestamps; order items and customizations; order modification history; order status; voice recording references; transcriptions and recording timestamps.
- FR-D4 [P1] Save every recording separately and associate it with its correct customer session.
- FR-D5 [P1] When customers leave, the waiter MUST tap "End Session". Archive the order, recordings and conversation history, then clear the active AI context.
- FR-D6 [P1] When new customers occupy the same table, create a completely new session. Never carry over a previous session's context.
- FR-D7 [P1] Do NOT close sessions automatically based on elapsed time.

## Speech recognition and error handling
- FR-S1 [P1] Support Indian English accents, regional pronunciations, noisy environments and mixed-language speech.
- FR-S2 [P1] Use the restaurant menu to improve food-name recognition.
- FR-S3 [P1] Highlight unclear speech and ask the waiter to verify it. NEVER guess missing items.
- FR-S4 [P1] Allow recording replay, transcript correction and manual item entry.

## Languages
- FR-L1 [P2] The interface, the menu names and the dish aliases exist in all five languages: English, Hindi, Telugu, Tamil and Kannada. The user can switch the interface language at any time.

## Final technical requirements
- FR-T1 [P1] Role-based authentication and permissions for administrators, restaurant staff and waiters.
- FR-T2 [P1] A shared backend and database so all three interfaces receive synchronized information in real time.
- FR-T3 [P1] Real microphone recording, speech-to-text, AI order extraction, contextual order modifications, persistent order storage, secure audio storage and real-time kitchen updates.
- FR-T4 [P1] A working prototype, not static screens. Prioritize the complete workflow from customer speech to kitchen preparation.
- FR-T5 [P1] Interfaces that are simple, fast, responsive and easy to use during busy restaurant hours.
</product_requirements>

---

<architecture>
## ARCH-1. Principles
1. The **database is the single source of truth.** Clients hold no authoritative state.
2. **Audio is saved before it is processed.** A transcription or AI failure never loses a recording.
3. **AI proposes, the waiter decides.** AI output is always a DRAFT. Nothing reaches the kitchen until the waiter confirms.
4. **Never guess.** Unresolved or low-confidence items are flagged, never silently filled in.
5. **AI is stateless and session-scoped.** The AI input is rebuilt from the database for one session on every call. No memory, cache or vector store spans sessions.
6. **History is append-only.** Orders, edits, cancellations and transcript corrections are recorded as events and never overwritten.
7. **Every row is tenant-scoped** by `restaurant_id`, and every query filters by it.

## ARCH-2. System overview

One `app` container serves the API, the WebSocket and the built frontend on **port 3000**. One `db` container runs PostgreSQL. Nothing else runs.

```
 Browser (Waiter phone | Kitchen tablet | Admin desktop)  -- one React app, three role routes
        |  http://host:3000   REST /api/v1/*  +  WebSocket /ws  +  static files
        v
 +----------------------- app container (FastAPI) -------------------------+
 | auth+RBAC | sessions/orders | voice pipeline | menu | reports | WS hub   |
 | in-process job runner (jobs stored in Postgres, resumed on boot)         |
 +------+------------------+----------------------+------------------------+
        |                  |                      |
   PostgreSQL         Sarvam AI (speech)     Supabase Storage (audio, S3 API)
   (db container)     Gemini (extraction)    fallback: local Docker volume
```

The frontend is built into the `app` image (multi-stage Dockerfile: Node build stage, then Python runtime with `ffmpeg`, non-root user). FastAPI serves it with single-page-app fallback. Pin versions, commit lockfiles, build on x86_64 and arm64.

## ARCH-3. Technical conventions
- UUID primary keys. Money in integer paise. Timestamps in UTC, displayed in `Asia/Kolkata`. Postgres extensions `pg_trgm` and `unaccent`.
- Auth: Argon2 password hashes, short-lived JWT access token plus rotating refresh token in an httpOnly cookie, PIN login for shared devices. If `JWT_SECRET` is empty, generate a random secret on first boot and store it in the `app_settings` table. Never ship a hard-coded secret.
- Jobs run in an in-process async runner. Job rows live in Postgres. On boot, resume jobs left `queued` or `running`.
- Generate OpenAPI and a typed TypeScript client from it. Use Noto Sans families so Devanagari, Telugu, Tamil and Kannada render correctly.

## ARCH-4. External services and keyless fallbacks

Each service has exactly one real implementation and one keyless fallback. If the key is present, use the real service. If it is absent, use the fallback and show a visible "key not set" notice (waiter screen and Admin settings). There are no provider-selection variables.

| Capability | Real service (needs key) | Fallback (no key) |
| --- | --- | --- |
| Speech-to-text | Sarvam AI Saaras, `SARVAM_API_KEY` | The waiter still records and stores real audio. The screen says "Speech-to-text key not set. Type or pick what the customer said." with a text box and sample phrases. The typed text becomes transcript v1 with `provider = manual`. |
| Order extraction | Gemini API, `GEMINI_API_KEY` | The `rules` parser (below), labelled "Demo parser" in the UI. |
| Audio storage | Supabase Storage via its S3-compatible API, `SUPABASE_S3_*` | Local Docker volume at `/data/audio`. |

**Sarvam (verify against current docs before coding).** Saaras supports 22 Indian languages including Hindi, Telugu, Tamil and Kannada, detects the language itself, and handles code-mixed speech such as Hinglish and Tanglish. The REST endpoint accepts clips under 30 seconds. Keyterm biasing accepts at most 50 terms of at most 64 characters each, and only on the model version named in the keyterms docs (`saaras:v4` when read). Confirm the current model name and use the one that supports keyterms. Biasing only nudges the result, so the menu matcher (ARCH-7, server steps 5 and 6) is the real defense against misheard dish names.

**Gemini (verify against current docs before coding).** Look up the current Flash-class model id and its structured-output (JSON schema) API. Keep the model id in one config value, `LLM_MODEL`, with a default you set after checking the docs. On HTTP 429 or any API failure, retry once, then fall back to the `rules` parser for that request and show "AI rate limit reached, using demo parser".

**Supabase Storage (verify against current docs before coding).**
- Free plan limits: 1 GB total storage and 50 MB per file. Voice clips are tens of KB, so this is ample.
- Use the standard `boto3` S3 client with: `endpoint_url = SUPABASE_S3_ENDPOINT` (format `https://<project_ref>.supabase.co/storage/v1/s3`), `region_name = SUPABASE_S3_REGION` (must match the project's region), path-style addressing, and the access key and secret key created in the Supabase dashboard's Storage S3 settings.
- The bucket `recordings` MUST be created as a **private** bucket by hand in the Supabase dashboard. The README documents this step. At startup the app checks that the bucket exists and is reachable. If it is missing, unreachable (for example a paused free-plan project) or the keys are empty, the app shows "Storage key not set" or "Storage unavailable" and uses the local volume.
- Use only `PutObject`, `GetObject` (with `Range`), `HeadObject` and `DeleteObject`. Confirm they are supported in the current Supabase S3 docs.
- Every `recordings` row stores `storage_backend` (`supabase` or `local`). Playback and deletion read from the backend recorded on that row, so a row written to local disk is still playable after Supabase becomes available.
- Object key: `{restaurant_id}/{session_id}/{recording_id}.{ext}`. The browser never contacts Supabase. The API streams audio (see ARCH-10).

**`rules` parser (keyless extractor).** A documented, tested deterministic parser built on the same menu matcher as the Gemini path. It MUST handle:
- quantities as digits, English words, romanized Hindi and Telugu words, and native numerals ("दो", "రెండు");
- add, remove, change/replace and "one more" patterns in English, Hindi and Telugu;
- references: "that" (the most recently mentioned item in this session) and "the starter" (category match).
For Tamil and Kannada it matches dish names through aliases only; full Tamil and Kannada sentences need the Gemini key. The README states this limit.

## ARCH-5. Data model

All tables carry `restaurant_id`. Orders also get a short human-readable `display_number` per restaurant per day (for example `A-042`) for kitchen tickets. The UUID stays internal.

| Table | Key columns and rules |
| --- | --- |
| `restaurants` | id, name, address, timezone (`Asia/Kolkata`), currency (`INR`), supported_languages[], settings (jsonb, includes recording notice text) |
| `app_settings` | key, value. Holds generated secrets and flags. |
| `users` | id, restaurant_id, name, email or phone, password_hash, pin_hash, role (`owner`, `manager`, `waiter`, `kitchen`), is_active |
| `user_permission_overrides` | user_id, permission, granted. Role defaults live in code. |
| `restaurant_tables` | id, restaurant_id, number or label, capacity, is_active. Unique (restaurant_id, number). |
| `menu_categories` | id, restaurant_id, name_i18n (en, hi, te, ta, kn), sort_order |
| `menu_items` | id, restaurant_id, category_id, name_i18n (en, hi, te, ta, kn), description_i18n, price_paise, is_available, is_veg, tags[] |
| `menu_item_aliases` | id, menu_item_id, text, language, script, kind (`native`, `romanized`, `colloquial`, `abbreviation`, `known_misrecognition`). Drives speech matching. |
| `menu_item_modifiers` | id, menu_item_id, group, name_i18n, price_delta_paise, is_required |
| `table_sessions` | id, restaurant_id, table_id, waiter_id, guest_count, status (`active`, `ended`), started_at, ended_at, ended_by. **Partial unique index: one active session per table** (`UNIQUE (table_id) WHERE status = 'active'`). |
| `orders` | id, restaurant_id, session_id, display_number, status (`new`, `preparing`, `ready`, `served`, `cancelled`), version (optimistic concurrency), confirmed_by, confirmed_at. One order is one kitchen ticket. A session has one or more. |
| `order_items` | id, order_id, menu_item_id, name_snapshot, price_snapshot_paise, quantity, instructions, modifiers (jsonb), state (`active`, `cancelled`, `replaced`), replaced_by_item_id. Snapshots keep history unchanged when the menu changes. |
| `order_events` | id, restaurant_id, session_id, order_id, order_item_id (nullable), type (`item_added`, `item_removed`, `item_replaced`, `quantity_changed`, `instructions_changed`, `order_cancelled`, `status_changed`), actor_user_id, source (`voice`, `manual`, `system`), recording_id (nullable), before (jsonb), after (jsonb), reason, created_at. **Append-only** (revoke UPDATE and DELETE, or use a trigger). |
| `recordings` | id, restaurant_id, session_id, order_id (nullable), waiter_id, storage_backend, storage_key, mime, duration_ms, size_bytes, sha256, started_at, stopped_at, status (`uploaded`, `processing`, `transcribed`, `failed`, `deleted`) |
| `transcripts` | id, recording_id, version, provider (`sarvam`, `manual`), model, language_detected, text, segments (jsonb: start, end, text, confidence, low_confidence), is_corrected, corrected_by, created_at. Corrections add a NEW version. Provider output is never overwritten. |
| `order_drafts` | id, session_id, recording_id (nullable), status (`pending_review`, `confirmed`, `discarded`), ops_proposed (jsonb, from the AI), ops_final (jsonb, after waiter edits), issues (jsonb), created_by, confirmed_at, opened_at. The proposed vs final difference feeds the accuracy report. |
| `jobs` | id, type, payload, status (`queued`, `running`, `done`, `failed`), attempts, run_after, error |
| `event_outbox` | seq (bigserial), restaurant_id, type, payload (jsonb), created_at |
| `audit_log` | id, restaurant_id, actor_user_id, action, target_type, target_id, ip, created_at |
| `idempotency_keys` | key, restaurant_id, request_hash, response, created_at |

Conversation history is derived: the ordered union of a session's transcripts, drafts and order events.

**Order rules**
- A confirmed draft either creates a new order (new items to cook) or modifies existing orders (changes to items already sent).
- Edits depend on the parent order's kitchen status. `new`: edit freely. `preparing`: allowed only after the waiter confirms a warning, and the kitchen gets a high-priority change. `ready` or `served`: no in-place edit; offer "cancel and add new item" and keep the old item in history.
- Replacing an item is ONE `item_replaced` event: the old item becomes `replaced` with `replaced_by_item_id` set, and a new `active` item takes its place. Never model it as an add plus a separate remove.
- Confirming a draft runs in ONE database transaction that writes order, items, events and outbox rows together. Use `orders.version` for concurrency and an `Idempotency-Key` so a double tap or retry cannot create a duplicate order.

## ARCH-6. Real-time layer
- A WebSocket authenticates with the access token and subscribes only to channels for its own `restaurant_id` and role (`kitchen`, `waiters`, `admin`, plus a per-table channel).
- **Transactional outbox:** every state change writes an `event_outbox` row in the SAME transaction. A publisher forwards new rows to connected sockets. A committed order is never lost between the database and the kitchen screen.
- Each event carries a monotonic per-restaurant `seq`. After reconnecting, the client calls `GET /api/v1/events?after_seq=N` to catch up. Delivery is at-least-once; clients de-duplicate by `seq`.
- Events: `session.started`, `session.ended`, `draft.ready`, `order.created`, `order.modified` (with a structured diff), `order.cancelled`, `order.status_changed`, `menu.changed`, `table.changed`.
- **Kitchen highlighting:** render the diff on the ticket. Added items in green, removed items struck through in red, quantity changes as old to new, instruction changes inline. A modified ticket stays highlighted with an alert until a kitchen user taps "Acknowledge". Browsers block audio before a user gesture, so the kitchen screen has an "Enable sound" button.
- Waiters see Preparing and Ready changes live. Admin counters update live. Use heartbeats, reconnect with exponential backoff, and a connection-status banner on every screen.

## ARCH-7. Voice pipeline

**Client (waiter app)**
1. Record with `getUserMedia` and `MediaRecorder`: `audio/webm;codecs=opus` where supported, `audio/mp4` on Safari and iOS. Detect support at runtime. Request echo cancellation, noise suppression and auto gain. Show an input-level meter and a timer. Keep the screen awake with the Wake Lock API. Stop automatically at 3 minutes.
2. **Insecure-context fallback (MUST).** Microphone access needs HTTPS or `localhost`, and judges may open the app by IP over plain HTTP. Check `window.isSecureContext`. If it is false, or permission is denied, show a clear explanation and three buttons: (a) record with the phone's own recorder through `<input type="file" accept="audio/*" capture>`, which works over HTTP; (b) upload an audio file; (c) type the order. The app never dead-ends.
3. On Stop, save the clip to an IndexedDB upload queue, then upload it. Remove it from the queue only after the server acknowledges. Send a client-generated idempotency token. The server issues the canonical recording id.

**Server (job runner)**
1. **Store** the original audio through the storage layer (ARCH-4) and create the `recordings` row. Return immediately.
2. **Normalize** to 16 kHz mono with `ffmpeg`. If the clip is longer than 25 seconds, split it into pieces of at most 25 seconds: cut at the longest silence before each 25-second mark (use `ffmpeg silencedetect`), or at exactly 25 seconds if there is no silence. Transcribe the pieces in parallel and stitch the transcript with correct timestamps. This keeps every Sarvam REST call under its 30-second limit.
3. **Transcribe** with Sarvam, language auto-detect on, and keyterms chosen in this order, trimmed to 50 terms of at most 64 characters: items already in the session's order, the restaurant's best-selling items, then names from the active menu. Without a Sarvam key, wait for the typed transcript instead (ARCH-4).
4. **Persist** transcript v1 with segment confidence and a `low_confidence` flag where Sarvam provides scores.
5. **Extract.** Call the extractor with: the transcript; the session's current order state (item ids, quantities, instructions, parent order status); the last N confirmed turns of THIS session only; and the menu candidates (the whole menu if it fits in the prompt, otherwise the top-K by fuzzy match). It returns schema-valid JSON:
   - `operations[]` of `add_item`, `remove_item`, `replace_item`, `change_quantity`, `set_instructions`, each with `target_order_item_id` (for existing items), `menu_item_id`, `quantity`, `instructions`, `source_text`, `confidence`, `needs_verification`, `reason`, and up to 3 `alternatives`;
   - `unresolved_mentions[]` and `clarifications[]`.
   The extractor can only return `menu_item_id` values from the candidate list. It cannot invent items.
6. **Resolve and validate in code**, independent of the model:
   - Normalize: Unicode NFC, lowercase, strip Latin diacritics, transliterate Indic scripts to Latin for comparison.
   - Match order: exact alias, then trigram or phonetic fuzzy match. Keep the score and the top 3 candidates.
   - Check that ids exist for this restaurant, items are available, quantity is 1 to 50, and referenced existing items are still `active` and not `served`.
   - Set `needs_verification = true` when the match score, the extractor confidence or the transcript segment is below a configurable threshold. Never auto-fill.
7. **Create the draft** (`pending_review`) and push `draft.ready` to that waiter's device.

**Waiter review screen** (FR-S3, FR-S4)
- Show the transcript with low-confidence words highlighted, an audio replay control, and the structured order below.
- Items flagged `needs_verification` look different and block "Confirm" until the waiter resolves them: pick an alternative, fix the transcript, enter an item manually, or remove it.
- Correcting the transcript creates transcript v2 and re-runs extraction for that recording. Manual item entry (menu search, including by alias in any of the five languages) is always available.

**Session-scoped context** (FR-C1, FR-D5, FR-D6)
- Build the AI input from the database by `session_id` and `restaurant_id` on EVERY call. Keep no conversation state in memory, caches or vector stores beyond a single call.
- `End Session` runs in one transaction: set `status = ended`, `ended_at`, `ended_by`; discard open drafts; make the session's orders, recordings, transcripts and events read-only except in admin views; delete any ephemeral per-session state. Never close a session on a timer.
- A new session at the same table gets a new id and an empty context.
- References ("that", "the starter", "one more coffee") resolve only against the current order state. If a reference matches several items, return a clarification listing the options. Do not pick one.
- Worked example: state = Chicken Lollipop x2, Chicken Biryani x1. Transcript = "change the chicken biryani to paneer biryani". Result = ONE `replace_item` operation targeting the biryani item. Final order = Chicken Lollipop x2, Paneer Biryani x1, with the replacement in history.

## ARCH-8. Authentication and permissions
- Roles: `owner`, `manager`, `waiter`, `kitchen`. Defaults live in code. Owners grant or revoke individual permissions per user through `user_permission_overrides` (FR-A5).
- Enforce every permission **on the server**, with a test per endpoint. Hiding a button is never the control.
- PIN login for staff on shared devices, with attempt limits and lockout. Password login for owner and manager.
- `DEMO_MODE=true` seeds demo users and shows one-tap demo logins (HG-10). When false, no demo accounts are created and no demo buttons are shown.

| Permission | owner | manager | waiter | kitchen |
| --- | --- | --- | --- | --- |
| dashboard.view, reports.view | yes | yes | no | no |
| menu.manage, tables.manage | yes | yes | no | no |
| staff.manage | yes | limited (cannot create owners) | no | no |
| staff.permissions.manage, settings.manage | yes | no | no | no |
| sessions.view_all, orders.history.view | yes | yes | no | no |
| recordings.view (audio and transcripts) | yes | grantable | no | no |
| sessions.start, sessions.end, drafts.create, orders.confirm, orders.modify | no | grantable | yes | no |
| recordings.record (own sessions only) | no | grantable | yes | no |
| orders.status.update (new, preparing, ready, served) | no | grantable | no | yes |
| kitchen.view | yes | yes | read-only status | yes |

## ARCH-9. Failure handling

| Failure | Required behavior |
| --- | --- |
| Sarvam key missing, call fails or times out | Audio stays saved. Show a "key not set" or "transcription failed" notice with Retry and a typed transcript. |
| Gemini key missing, rate-limited, or invalid JSON returned | Retry once, then use the `rules` parser or show the raw transcript with manual item entry. Never fabricate an order. |
| Low-confidence speech or unmatched item | Highlight and require waiter verification. Never guess. |
| Network drops while recording or uploading | The clip stays in the IndexedDB queue and uploads on reconnect. The UI shows the pending state. |
| Double tap on Confirm, or a retried request | The idempotency key returns the original result and creates no duplicate order. |
| Two users edit the same order | `409` version conflict. Show the latest state with a diff and let the user re-apply. |
| WebSocket disconnects | Banner, backoff reconnect, catch up from `after_seq`. |
| Mic permission denied, insecure context or unsupported codec | Instructions plus the three fallbacks in ARCH-7, client step 2. |
| Edit requested on an order already `ready` or `served` | Follow the order rules in ARCH-5. |
| Supabase keys missing, bucket missing or service unreachable | Notice, then use the local volume. Keep the app running. |

## ARCH-10. Audio security and privacy
- Audio is never served from a public URL and the browser never contacts Supabase. `GET /api/v1/recordings/{id}/audio` checks the `recordings.view` permission (or ownership by the recording waiter), writes to `audit_log`, reads from the backend stored on the row, and streams with HTTP **Range** support (needed for seeking and for Safari playback).
- Compute and store `sha256`. Validate MIME type by sniffing. Enforce a maximum upload size.
- Recordings and transcripts are personal data (India's Digital Personal Data Protection Act applies). Show the customer recording notice from settings on the waiter's table screen. Let an owner delete a recording on request (delete the file from its backend and set the row to `deleted`; keep the transcript unless the owner also removes it). State in the README that the owner should confirm legal requirements. No automatic retention purge is built.
- Secrets only in environment variables. Rate-limit login and upload. Restrict CORS to the app's origin. Set secure headers and cookie flags. Never log audio or full transcripts at info level.

## ARCH-11. API surface (under `/api/v1`)
- **Ops:** `GET /health`, `GET /config` (which keys are missing, demo mode, active storage backend), `WS /ws`, `GET /events?after_seq=`.
- **Auth:** `POST /auth/login`, `/auth/pin-login`, `/auth/demo-login` (only when `DEMO_MODE=true`), `/auth/refresh`, `/auth/logout`.
- **Admin:** CRUD `/menu/categories`, `/menu/items`, `/menu/items/{id}/aliases`, `/menu/items/{id}/modifiers`, `/tables`, `/staff`, `/staff/{id}/permissions`; `GET/PUT /settings`; `GET /sessions`, `/orders`, `/orders/{id}/history`; `GET /sessions/{id}/recordings`; `GET /recordings/{id}/audio`; `DELETE /recordings/{id}`; `GET /reports/volume`, `/reports/accuracy`, `/reports/staff`.
- **Waiter:** `GET /tables`; `POST /tables/{id}/sessions`; `POST /sessions/{id}/recordings` (multipart, idempotency token); `GET /recordings/{id}`; `POST /recordings/{id}/transcript` (typed or corrected text); `POST /recordings/{id}/reprocess`; `GET /drafts/{id}`; `PATCH /drafts/{id}`; `POST /drafts/{id}/confirm` (requires `Idempotency-Key`); `POST /sessions/{id}/manual-items`; `POST /sessions/{id}/end`.
- **Kitchen:** `GET /kitchen/orders?status=`; `PATCH /orders/{id}/status`; `POST /orders/{id}/events/{event_id}/ack`.
- One error model (`code`, `message`, field errors). `409` on version conflicts, with the current state. Return `{"code": "key_missing", "service": "sarvam|gemini|supabase"}` where a key is absent, and make the UI show a friendly notice.

## ARCH-12. Frontend and reports
- One React app with role-gated routes (`/waiter`, `/kitchen`, `/admin`) sharing a design system and the generated API client. TanStack Query holds server state; WebSocket events patch or invalidate the cache.
- **Login (the main screen):** app name, three demo-role buttons when `DEMO_MODE` is on, and the normal login form. A small status strip shows "Speech: Sarvam / demo (key not set)", "AI: Gemini / demo parser", "Storage: Supabase / local", so a judge instantly sees what runs without keys.
- **Waiter (phone, one-handed):** tap targets of at least 48 px, a bottom action bar (Record, Confirm, End Session), a table grid with session status at a glance, drafts persisted locally so a refresh loses nothing.
- **Kitchen (tablet, landscape):** columns for New, Preparing and Ready; large type readable from a distance; the whole ticket visible without hidden fields; modified-ticket highlight; screen kept awake; the sound button.
- **Admin (desktop-first, responsive):** summary cards, charts and filterable tables.
- **Languages:** UI strings in English, Hindi, Telugu, Tamil and Kannada with a language switcher. Menu names show from `name_i18n` in the viewer's language, falling back to English.
- **Report definitions (FR-A9):**

| Report | Definition |
| --- | --- |
| Order accuracy | Share of AI-proposed operations the waiter accepted unchanged, computed from `order_drafts.ops_proposed` vs `ops_final`. Also show the transcript-correction rate and the manual-entry rate. |
| Order volume | Orders and items per hour and per day, plus revenue from price snapshots. |
| Staff activity | Per waiter: sessions started, orders confirmed, average time from `draft.ready` to confirm. Per kitchen user: average time from New to Ready. |

## ARCH-13. Non-functional targets (measure and report them, do not just claim them)
- Stop-recording to the editable review screen: about 6 seconds at the median for clips up to 15 seconds with Sarvam and Gemini keys set. Without keys, the typed transcript appears instantly.
- Confirm to the ticket on the kitchen screen: under 1 second at p95 on the same network.
- The kitchen screen stays responsive with 100 or more active tickets.
- Cold start after images are built: app healthy and serving `/` within about 60 seconds.
- No data crosses restaurants (automated tenant-isolation test).

## ARCH-14. Repository layout

```
docker-compose.yml        Dockerfile        .env.example        README.md
apps/
  web/                    React app (waiter, kitchen, admin routes)
  api/app/
    api/                  routers: auth, menu, tables, sessions, orders, drafts, recordings, kitchen, reports, ws, config
    core/                 config, security, permissions, idempotency
    db/                   models, Alembic migrations, outbox publisher, seed
    services/             sessions, orders, voice, matching, realtime, reports
    providers/            stt (sarvam, manual), extractor (gemini, rules), storage (supabase, local)
    jobs/                 job runner, voice processing
seed/                     sample Indian menu, demo users, tables
eval/                     golden transcripts, expected operations, runner
tests/                    api, e2e (Playwright), isolation, rbac
```

`.env.example` MUST list, with placeholder values and one-line comments: `DATABASE_URL`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `DEMO_MODE`, `SEED_DEMO_DATA`, `JWT_SECRET`, `SARVAM_API_KEY`, `GEMINI_API_KEY`, `LLM_MODEL`, `SUPABASE_S3_ENDPOINT`, `SUPABASE_S3_REGION`, `SUPABASE_S3_ACCESS_KEY_ID`, `SUPABASE_S3_SECRET_ACCESS_KEY`, `SUPABASE_STORAGE_BUCKET`. Leave every key empty.

**Seed data** (loaded automatically on first boot, idempotent): one restaurant; at least 40 menu items across categories, each with names in all five languages and aliases (native-script and romanized) in English, Hindi and Telugu, for example biryani, "बिरयानी", "బిర్యానీ", plus a few known misrecognitions; 8 or more tables; one demo user per role; a few days of sample orders, drafts and events so the admin dashboard and reports show real numbers on first load. Native speakers should review the aliases.
</architecture>

---

<delivery_plan>
Complete each phase, run its tests, re-run HG-9, and commit before starting the next.

| Phase | Deliverable | Exit check |
| --- | --- | --- |
| 0. Gate skeleton | Dockerfile, `docker-compose.yml`, `.env.example`, health endpoint, auto-migration and seed, login screen with demo buttons and the service status strip, README top section | HG-1 to HG-10 pass on a clean clone |
| 1. Vertical slice, no audio | Tables, sessions, menu with aliases, typed transcript, `rules` parser, matcher, draft, confirm, live kitchen ticket | AT-3, AT-4, AT-5 pass with no keys |
| 2. Real audio | Mic recording, upload queue, insecure-context fallbacks, local and Supabase storage, Sarvam integration, transcript view with low-confidence highlighting, replay, correction, reprocess | AT-6, AT-9 pass |
| 3. Gemini and contextual changes | Gemini extraction, replace, remove, quantity and instruction changes, order edit rules, kitchen diff highlight with acknowledge, End Session archiving, isolation tests | AT-7, AT-8 pass |
| 4. Admin panel | Menu, tables, staff and permission controls, sessions, order and modification history, recording access with audit log, reports, settings | AT-10, AT-11, AT-12 pass |
| 5. Languages and hardening | Tamil and Kannada strings and aliases, failure handling from ARCH-9, measured targets from ARCH-13, final README | AT-13 and the full acceptance run |

If time runs short, cut in this order: Tamil and Kannada polish, report chart depth, settings beyond restaurant info and the recording notice. NEVER cut the P0 gate or any P1 requirement.
</delivery_plan>

<acceptance_tests>
The prototype is accepted only when all of these pass. Automate them with pytest and Playwright and name each test after its ID.

- **AT-1 (HG-2, HG-4, HG-5):** clean clone, no `.env`: `docker compose up --build` reaches healthy and serves the main screen with no keys.
- **AT-2 (HG-3, HG-10):** `GET /` returns the app (title and `data-testid="app-root"`), and each demo role logs in and reaches its own screen.
- **AT-3 (FR-C2, no keys):** typed transcripts reproduce the worked example in English ("change the chicken biryani to paneer biryani"), Hindi ("चिकन बिरयानी की जगह पनीर बिरयानी कर दो") and Telugu ("చికెన్ బిర్యానీ బదులు పనీర్ బిర్యానీ ఇవ్వండి"). The final order is exactly Chicken Lollipop x2 and Paneer Biryani x1, and the replacement is in the history. Native speakers should check the wording.
- **AT-4 (FR-C4):** "add one more coffee", "remove the starter" and "change that to paneer biryani" resolve correctly against context. An ambiguous reference produces a clarification, not a guess.
- **AT-5 (FR-T2, FR-K1, FR-K3):** the waiter confirms in one browser context and the kitchen sees the ticket in another within the ARCH-13 target. A later modification shows highlighted and stays so until acknowledged. Status changes flow back to the waiter.
- **AT-6 (FR-S3, FR-S4):** unclear or unmatched speech is highlighted and blocks confirmation until the waiter verifies it. Replay, transcript correction and manual item entry work.
- **AT-7 (FR-C1, FR-D6):** two tables run independent sessions at once. A new session at a reused table carries no earlier context (a sentinel phrase from session A never appears in any input or output of session B).
- **AT-8 (FR-D5, FR-D7):** End Session archives everything and clears the AI context. No session ever closes on a timer.
- **AT-9 (FR-D1, FR-D4, ARCH-10):** each recording is stored under its own session, plays back only for permitted users through the API with Range support, and each access is in `audit_log`. With the Supabase keys empty, the app shows the notice and stores to the local volume, and later playback of that recording still works.
- **AT-10 (FR-T1, FR-A5):** every endpoint enforces its permission on the server (one test per endpoint and role). An owner's grant or revoke of a single permission changes that user's access immediately. One restaurant can never read another's data.
- **AT-11 (HG-4):** with `SARVAM_API_KEY`, `GEMINI_API_KEY` and the Supabase variables all empty, the app starts, the main screen loads, and each affected feature shows its "key not set" message and works through its fallback.
- **AT-12 (FR-A8, FR-A9):** on the seeded sample data, the reports return the exact expected numbers for accuracy, volume and staff activity. The recordings page lists recordings per session, plays them, and shows every transcript version only to users with `recordings.view`.
- **AT-13 (FR-L1):** the interface switches between all five languages without a reload, every screen renders Tamil and Kannada text correctly, and each seeded dish name in Tamil and Kannada resolves to the right menu item through the matcher.

**Additional test practice**
- Extraction golden set in `eval/`: at least 60 utterances across English, Hindi, Telugu and mixed speech, covering quantities in words and native numerals, additions, removals, replacements, ambiguous references, unclear items and off-menu items. Report item-match precision and recall, operation accuracy and the **false-guess rate** (an item put in an order unflagged when it should have been flagged; target zero). Run it for the `rules` parser, and for Gemini only if a key is available.
- Speech-to-text: if a Sarvam key is available, record a few real clips per priority language (accented, noisy, mixed-language) and report word error rate and menu-item hit rate. Do not use text-to-speech clips as test audio and do not quote vendor accuracy claims as your own results.
- Playwright end-to-end tests use Chromium's fake audio capture (`--use-fake-device-for-media-stream` with `--use-file-for-fake-audio-capture`) and the keyless fallbacks. CI needs no keys.
</acceptance_tests>

<assumptions>
Use these instead of asking.
- One restaurant is seeded, but the schema and every query are multi-tenant.
- Currency is INR; time zone is `Asia/Kolkata`.
- Out of scope: payments, billing, GST and tax, inventory, delivery, customer-facing apps, multi-branch reporting, installable-app (PWA) support, and an automatic audio retention purge. Show order subtotals from price snapshots only.
- Kitchen staff own all four status updates. Waiters see statuses but cannot change them unless an owner grants it.
- Customer speech is captured through the waiter's device. There is no customer-facing app.
- Default demo credentials are for the hackathon only and are labelled as such in the README.
</assumptions>

<final_report_format>
When you finish, reply with exactly these parts, in this order:
1. **Gate check (HG-9):** the exact commands you ran from a clean clone and their outputs. If you could not run Docker, say so explicitly and list what you ran instead.
2. **Requirement table:** one row per ID (`HG-*`, `FR-*`, `AT-*`) with Status (`pass`, `fail`, `skipped`, `not verified`), Evidence (command, test name or file path) and a short note. Never mark `pass` without evidence.
3. **Measured numbers:** the ARCH-13 targets with the values you measured, or "not measured".
4. **What runs without keys, and what needs keys:** a short list for Sarvam, Gemini and Supabase.
5. **Known limitations and deviations from this prompt,** each with the reason.
6. **Repo URL and the single command to run.**
</final_report_format>
