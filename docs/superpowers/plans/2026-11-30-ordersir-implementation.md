# OrderSir implementation plan

> **For agents in fresh chat sessions.** Start with [`state.md`](../../../state.md), then read your ticket and its linked specs. Use `superpowers:executing-plans` for the ticket you own. Record progress in the ledger through the team lead.

**Goal.** Ship a keyless Docker demo where a waiter reviews a draft and sends it to a live kitchen board, then exercise the same workflow with real volunteer speech when credentials are available.

**Architecture.** A React app and FastAPI share a single origin on port 3000. PostgreSQL owns order state, transactions and the outbox. The voice module saves audio, then submits typed or extracted proposals through the same draft workflow.

**Stack.** React, TypeScript, Vite, Tailwind, TanStack Query, react-router and react-i18next. Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, PostgreSQL 16 and Docker Compose. Sarvam, Gemini and Supabase are optional at runtime.

**Specs.** [MVP](../../MVP.md) controls release scope. [Design](../../DESIGN.md) controls the UI. The [original brief](../../../PROMPT.md#original-brief-v3) supplies implementation detail where it agrees with the MVP. See [Team](../../TEAM.md) and [Pitch](../../PITCH.md) for ownership and submission copy.

## Working agreement

- Each feature pair follows one user outcome. An API ticket proves that outcome through HTTP and PostgreSQL. A web ticket proves the corresponding user journey against shared contract fixtures, then checks the live endpoint when its API ticket merges. Delivery tickets prove runnable project, judge or submission outcomes. Keep each PR inside one lane.
- Initialize the workspace first. Freeze HTTP/event shapes and representative fixtures during OS-01. The first feature batch starts after OS-04 proves the keyless launch. Waiter confirmation is always a server-side gate. All frontend tickets use the [design spec](../../DESIGN.md), its three named skills and the [five visual references](../../../design-inspo).
- Each ticket starts from the latest `main` with all listed blockers merged. For fixture-first web tickets, the API partner is a **live verification dependency**, so development can begin as soon as the listed blockers clear. Require live verification before merging that web ticket. Each ticket uses the specified branch in its own workspace or worktree.
- Use `sujal-suhaas/ordersir`. Each member pushes from their own GitHub account. The team lead (`sujal-suhaas`) approves and merges teammate PRs. For a lead-owned ticket, a teammate can open the same-repository PR so the lead can approve and merge it where GitHub permits. If the lead opens the PR, or a review rule requires someone other than the last pusher, a teammate provides the formal approval and the lead merges. [GitHub review rules](https://docs.github.com/en/pull-requests/how-tos/review-pull-requests/approving-a-pull-request-with-required-reviews)
- On each ticket, add its named acceptance check, show a failure for behavior the ticket adds where practical, implement, run the targeted and relevant regression checks, then commit with the specified message and push. Open a PR into `main` with the ticket ID, scope, exact checks/results, merge dependencies and a handoff note. Use the proposed message for the squash merge if squashing. The lead records the PR, merge SHA and evidence in `state.md`.
- Run API checks from `apps/api/` with `python -m pytest tests/<ticket-file>.py` against a disposable PostgreSQL database. Run web checks from `apps/web/` with `npm run typecheck` and `npx playwright test e2e/<ticket-file>.spec.ts`. Use the README’s fixture and live commands to select the test target. The live target uses the packaged app at port 3000.
- Keep secrets and real clips out of Git, logs and build contexts. Keep the published app keyless, with demo accounts and synthetic data. No frontend build should depend on a developer’s machine, a paid key or a running speech provider.

## Project structure

| Area | Responsibility and public boundary |
| --- | --- |
| `apps/api/app/identity/` | Demo and staff sessions, token handling, restaurant and role checks. Feature code gets an authenticated principal. |
| `apps/api/app/service/` | Owns menu and table reads, table sessions, draft validation, confirmation, tickets, acknowledgments and the outbox. Consumers call the service via HTTP or the voice draft seam. Keep transactions and persistence close to these workflows. |
| `apps/api/app/voice/` | Owns recording jobs, privately stored audio, transcripts, the rules parser and provider adapters. It submits validated proposal data to the service module. The provider adapters never send orders. |
| `apps/web/src/features/{entry,service}/` | Role entry and restaurant workflows. Share the API client and visual primitives under `apps/web/src/shared/`. Each route uses a small feature interface instead of reaching into another route’s state. |
| `contracts/`, `eval/` | The checked-in API snapshots and fixtures, and synthetic multilingual examples with expected outcomes. |
| `apps/api/tests/`, `apps/web/src/features/`, `apps/web/e2e/` | API/DB integration, web feature tests and two-context Playwright journeys. Put deployment and test commands in the root README. |

Use `apps/api/app/main.py` for composition and common HTTP setup. Keep migrations in `apps/api/alembic/versions/`; if two branches advance the same migration head, rebase and linearize before merging. Run one FastAPI worker for the in-memory WebSocket broadcaster and persistent outbox. Reuse framework facilities for routing, settings and validation. Add a new shared abstraction when multiple callers have a concrete need for it.

## Contract to freeze in OS-01

Write `contracts/v1.openapi.json` and fixture responses in `contracts/fixtures/`. The frontend generates its client from the checked-in contract. Backend tests check the schema and fixture behavior for routes delivered in each ticket. Add fields compatibly or update both paired tickets before merging a breaking change. Under `/api/v1`:

| Flow | HTTP surface and minimum behavior |
| --- | --- |
| Entry | `GET /health` returns `{status:"ok"}` when ready. `GET /config` returns `demo_mode` and service states without credentials. `POST /auth/demo-login` accepts `{role:"waiter"\|"kitchen"\|"admin"}` and returns the principal and access token. `POST /auth/login`, `/auth/refresh` and `/auth/logout` handle regular entry and session renewal. `GET /menu/items` and `GET /tables` return seeded lists where authorized. |
| First ticket | `POST /tables/{table_id}/sessions` accepts `{guest_count}`. `GET /sessions/{session_id}` returns status and tickets. `POST /sessions/{session_id}/drafts` accepts `{text,source}` for `typed` or `sample`, or manual menu items. `GET /drafts/{id}`, `PATCH /drafts/{id}` and `POST /drafts/{id}/confirm` serve every draft source. A draft includes ID, session, source, text, revision, editable items or operations and issues. Confirmation sends `Idempotency-Key` and `{revision,acknowledge_preparing_change}` and returns committed ticket IDs and versions. `GET /kitchen/orders` returns authoritative tickets. |
| Live and changes | `WS /ws` at the site root authenticates with the access token in its first message. A same-origin authenticated connection receives permitted events with monotonic `seq`, type and relevant IDs. `GET /events?after_seq=` recovers events within that same authorization scope. Ticket creation, state changes and acknowledgments invalidate the relevant queries. Use `PATCH /orders/{id}/status` with `{status,version}`, `POST /orders/{id}/events/{event_id}/ack` and `POST /sessions/{id}/end`. A modification draft carries the expected versions of affected tickets. |
| Voice | `POST /sessions/{id}/recordings` accepts multipart audio and `Idempotency-Key`. `GET /recordings/{id}` reports status, transcript and optional draft ID. `POST /recordings/{id}/transcript` accepts typed or corrected text, `POST /recordings/{id}/reprocess` retries processing, and `GET /recordings/{id}/audio` streams permitted audio with Range support. Owner can delete clips with `DELETE /recordings/{id}`. |

Use UUIDs, UTC timestamps and integer paise. A ticket exposes table label, confirmed time, status, source, version, item IDs, quantities, instructions and any unacknowledged change. Use consistent snake_case fields and `{code,message,field_errors}` for failures. Return a stable `409` with current state on version conflict or blocked session closure. Enforce restaurant, role and session access from the principal on HTTP, socket, catch-up and private audio paths. Preserve confirmed tickets on retry and reconnect. Ensure the replay cursor cannot skip a committed event even if concurrent transactions finish in a different order. Reload the authorized ticket snapshot on reconnect.

Freeze one Python draft seam alongside the HTTP contract. The service owns draft validation and persistence, and accepts a principal, session ID, transcript source, text and optional recording ID. Its extractor receives the text, menu candidates and current session state and returns proposed operations and issues. The deterministic parser and Gemini implement the same extractor interface. The recording workflow calls that same draft seam after transcription, which keeps provider behavior out of ticket confirmation.

## Tickets

### OS-01 Scaffold the project and freeze the shared contract

**Owner:** Team lead · **Branch:** `chore/os-01-project-scaffold` · **Blockers:** A first commit on `main` containing the planning docs. The lead makes this initial commit with `docs: initialize OrderSir implementation handoff`.

**Read:** [MVP submission gate](../../MVP.md#submission-gate), [Team](../../TEAM.md), [original brief](../../../PROMPT.md#original-brief-v3) for ARCH-3, ARCH-11 and ARCH-14, and the contract above.

- [ ] Create the directory structure, Compose and Dockerfile, blank-key `.env.example`, lockfiles, ignore rules and README commands. Establish migration, test, typecheck and lint entry points. This infra ticket owns packaging and project configuration. OS-02 and OS-03 supply the app code the packaging consumes.
- [ ] Freeze the OpenAPI snapshot and named JSON fixtures for each flow above. The backend teammate reviews request and response examples. The frontend teammate verifies that the snapshot generates a typed client with all intended operations.
- [ ] **Acceptance.** `docker compose config --quiet` works with no `.env`; `docker compose up -d --wait db` starts healthy Postgres with no published DB port. Validate the contract and JSON fixtures and verify the client generates. README explains how to start the app once OS-04 qualifies the full image.
- [ ] **Commit and push.** `chore: scaffold OrderSir workspace and freeze the v1 contract`.

### OS-02 Open a seeded restaurant through the API

**Owner:** Backend teammate · **Branch:** `feat/backend/os-02-demo-access` · **Blockers:** OS-01.

**Read:** [MVP submission gate](../../MVP.md#submission-gate), [original brief](../../../PROMPT.md#original-brief-v3) for HG-7, HG-10, ARCH-3 and ARCH-8, and `contracts/v1.openapi.json` entry operations and fixtures.

- [ ] Implement health/readiness, migrations, repeatable demo seed, principal and refresh handling, normal and demo entry, protected seeded menu and table reads, and same-origin static app serving from the packaged web build. Limit auth cookies appropriately and never expose vendor keys through config.
- [ ] **Acceptance.** `test_demo_access.py` verifies health, all three demo roles, refresh/logout, role and tenant denial, idempotent seed, and absence of demo login when disabled. A realistic API client can sign in and read the authorized menu and table data.
- [ ] **Commit and push.** `feat(api): serve seeded restaurant access for demo roles`.

### OS-03 Enter the three demo views from the browser

**Owner:** Frontend teammate · **Branch:** `feat/frontend/os-03-demo-entry` · **Blockers:** OS-01. **Live verification:** OS-02.

**Read:** [MVP submission gate](../../MVP.md#submission-gate), [Design](../../DESIGN.md) and [references](../../../design-inspo), plus entry schemas and fixtures in `contracts/`.

- [ ] Build the actual OrderSir landing page with `data-testid="app-root"`, one-tap Waiter, Kitchen and Admin entry, normal sign-in and provider notices. Route each role to its own screen, with the seeded waiter floor plan, kitchen’s empty queue and Admin’s read-only menu and tables.
- [ ] **Acceptance.** `demo-entry.spec.ts` enters all three roles, checks their distinctive content, signs out, and covers demo buttons hidden when disabled. Verify role redirects, keyboard focus, and the design at phone and desktop widths. Run the same role smoke test against OS-02 before merge.
- [ ] **Commit and push.** `feat(web): build the OrderSir login and three role entry views`.

### OS-04 Prove the keyless launch from a clean clone

**Owner:** Team lead · **Branch:** `test/os-04-keyless-launch` · **Blockers:** OS-01, OS-02, OS-03.

**Read:** [MVP submission gate](../../MVP.md#submission-gate), [original brief](../../../PROMPT.md#original-brief-v3) for HG-1 to HG-10, and README.

- [ ] Add a delivery smoke runner and finalize the README’s launch section. Exercise an exact fresh checkout with no `.env` and relevant variables unset. Keep the commands reusable for later phases.
- [ ] **Acceptance.** `docker compose up --build -d --wait` starts healthy services on port 3000. Root serves the real OrderSir login and `GET /api/v1/health` returns OK. The live browser smoke enters all three roles. Record commands, checkout SHA and outputs. Start the next batch only after this works.
- [ ] **Commit and push.** `test(delivery): qualify the keyless Docker launch`.

### OS-05 Confirm the first reviewed order through the API

**Owner:** Backend teammate · **Branch:** `feat/backend/os-05-first-ticket` · **Blockers:** OS-04.

**Read:** [MVP workflow and checks](../../MVP.md#what-the-team-builds-first), [original brief](../../../PROMPT.md#original-brief-v3) for FR-W2, FR-W5–8, ARCH-5–7 and AT-3–5, and first-ticket/live contracts and fixtures.

- [ ] Implement table session creation and first-order drafts with typed, sample and manual inputs. Implement the shared deterministic menu matcher and parser under `voice/`, with English, Hindi and Telugu starting examples in `eval/`. Reuse the parser in OS-07 and OS-09. Confirm valid drafts transactionally and emit the committed kitchen event through the outbox.
- [ ] **Acceptance.** `test_first_ticket.py` proves the sample yields Chicken Lollipop ×2 and Chicken Biryani ×1 and produces zero visible kitchen tickets until review and confirmation. A successful retry returns the original result. Concurrent starts cannot create two active sessions. Off-menu and unresolved items block confirmation. Another restaurant cannot read the ticket or subscribe to its events. Keyless tests use the real database and deterministic parser.
- [ ] **Commit and push.** `feat(api): confirm reviewed keyless drafts into live kitchen tickets`.

### OS-06 Review and send the first order in the browser

**Owner:** Frontend teammate · **Branch:** `feat/frontend/os-06-first-ticket` · **Blockers:** OS-04. **Live verification:** OS-05.

**Read:** [MVP workflow and checks](../../MVP.md#what-the-team-builds-first), [Design](../../DESIGN.md) and [references](../../../design-inspo), and first-ticket/live schemas and fixtures.

- [ ] Build table selection, guest count, sample and typed entry, transcript and item review, manual menu entry, inline issue resolution and a single confirm action. Build the initial kitchen ticket view with an authorized event connection and query refresh.
- [ ] **Acceptance.** `first-ticket.spec.ts` uses two browser contexts. Kitchen remains unchanged while the waiter edits the draft. One confirmed ticket shows the right table, quantities and instructions. A flagged draft gives an actionable issue, and retried confirmation does not produce a second ticket. Verify the floor map, accessible review controls and kitchen ticket readability at the design widths.
- [ ] **Commit and push.** `feat(web): send reviewed sample orders from waiter to kitchen`.

### OS-07 Change orders and close the table through the API

**Owner:** Backend teammate · **Branch:** `feat/backend/os-07-ticket-lifecycle` · **Blockers:** OS-05.

**Read:** [MVP operating defaults](../../MVP.md#operating-defaults), [original brief](../../../PROMPT.md#original-brief-v3) for FR-C1–4, ARCH-5–7 and AT-7–8, and live/change schemas and fixtures.

- [ ] Add context-bound replacement, removal, quantity and instruction changes, stage progression, outbox replay and persistent change acknowledgment. Add transactional session end once all tickets are terminal and reject stale revisions at confirmation. Keep the existing ticket intact when a Ready or Served replacement becomes a new ticket.
- [ ] **Acceptance.** `test_ticket_lifecycle.py` exercises New → Preparing → Ready → Served. The English, Hindi and Telugu biryani replacement ends with Chicken Lollipop ×2 and Paneer Biryani ×1 and one replacement event. Preparing requires warning acknowledgment from the waiter and a separate persistent acknowledgment from the kitchen. Ambiguous references block. A stale draft yields `409`. A Ready or Served replacement creates a separate ticket and preserves the old ticket. Closing an active table returns blocking ticket IDs, and reuse starts empty. Reconnect replay returns only authorized events and skips none when order writes commit concurrently.
- [ ] **Commit and push.** `feat(api): manage order changes, kitchen stages and table closure`.

### OS-08 Manage a changed order through the browser

**Owner:** Frontend teammate · **Branch:** `feat/frontend/os-08-ticket-lifecycle` · **Blockers:** OS-06. **Live verification:** OS-07.

**Read:** [MVP operating defaults](../../MVP.md#operating-defaults), [Design](../../DESIGN.md) and [references](../../../design-inspo), and live/change schemas and fixtures.

- [ ] Build kitchen status lanes and full detail, Preparing warning and change diff, acknowledgment, waiter-facing ticket status, session end and reconnect recovery. Give conflicts a path back to the latest draft review.
- [ ] **Acceptance.** `ticket-lifecycle.spec.ts` covers the two-context Preparing replacement, persisted change highlight after reload, kitchen acknowledgment, waiter status reflection, disconnect/reconnect and blocked versus successful table closure. Verify the labeled kitchen actions, keyboard dismissal/focus return and reduced-motion behavior in Chrome.
- [ ] **Commit and push.** `feat(web): show kitchen stages and persistent order changes`.

### OS-09 Turn stored audio into a reviewable draft

**Owner:** Team lead · **Branch:** `feat/voice/os-09-recording-to-draft` · **Blockers:** OS-05 and OS-06.

**Read:** [MVP capture and audio defaults](../../MVP.md#what-the-team-builds-first), [original brief](../../../PROMPT.md#original-brief-v3) for ARCH-4, ARCH-7, ARCH-9 and ARCH-10, and voice schemas and fixtures. Verify the current Sarvam, Gemini and Supabase docs before implementing their adapters.

- [ ] In `voice/`, store audio first using a private Supabase bucket or local volume, then persist status and process saved recordings. Normalize and split audio to fit the verified Sarvam limit. Add a bounded retry and typed transcript fallback. Validate Gemini output through the common draft seam, with deterministic fallback to the OS-05 parser. Include authorized playback, transcript versioning, audited access and owner deletion for post-demo cleanup.
- [ ] **Acceptance.** `test_recording_to_draft.py` verifies saved audio after a simulated time-out, local Range playback, cross-tenant denial, typed correction into a reviewable draft, provider outage fallbacks, deduplicated upload retries and deletion from the storing backend. No provider result confirms a ticket. Run a real volunteer clip only with available keys and record which integrations were exercised.
- [ ] **Commit and push.** `feat(voice): process private recordings into reviewable order drafts`.

### OS-10 Capture and correct speech from the waiter’s device

**Owner:** Frontend teammate · **Branch:** `feat/frontend/os-10-capture-and-review` · **Blockers:** OS-06. **Live verification:** OS-09.

**Read:** [MVP workflow and audio defaults](../../MVP.md#what-the-team-builds-first), [Design](../../DESIGN.md) and [references](../../../design-inspo), and voice/first-ticket schemas and fixtures.

- [ ] Add start/stop recording, permission and browser-capability checks, retryable upload queue, playback, processing state, transcript correction and retry. Feed the existing draft-review screen. Keep upload and text entry available if the mic or transcription cannot be used.
- [ ] **Acceptance.** `voice-capture.spec.ts` proves fake browser mic capture enters the same review as the keyless text path. Deny mic permission and complete a sample order. Interrupted upload resumes once. Stored audio can be replayed and its transcript corrected. Confirm the recording and reduced-motion states at phone width.
- [ ] **Commit and push.** `feat(web): capture and correct waiter recordings before confirmation`.

### OS-11 Rehearse and package the hackathon submission

**Owner:** Team lead · **Branch:** `docs/os-11-hackathon-submission` · **Blockers:** OS-04, OS-05, OS-06, OS-07, OS-08, OS-09 and OS-10. Pitch drafting may begin earlier.

**Read:** [MVP acceptance checks](../../MVP.md#acceptance-checks), [Pitch](../../PITCH.md), [Design review checklist](../../DESIGN.md#implementation-review), README and the ledger entries for all blockers.

- [ ] Repeat the keyless smoke from a fresh public checkout. Rehearse first order, Preparing replacement, acknowledgment, restart persistence and reconnect. Run a consented voice rehearsal with available keys, and the same scripts on paper for comparison. Record time to kitchen, wrong or missing items, corrections and actual provider results with sample sizes. Mark any checks unavailable in the run. Delete volunteer clips after judging and clear the upload queue.
- [ ] Export a searchable `docs/OrderSir-pitch.pdf`. Check that text extraction covers problem, solution, user estimates, dependency fallback and launch plan. Record the public submission SHA, port and exact launch command.
- [ ] **Acceptance.** Clean keyless boot and the waiter-to-kitchen flow pass at the tagged or recorded SHA. PDF text is extractable. The ledger links the evidence and identifies tests or measurements still unverified. Provider limitations do not block the keyless submission.
- [ ] **Commit and push.** `docs: package the OrderSir pitch and submission evidence`.

## Review focus

| Failure or boundary | Owning check |
| --- | --- |
| A retry races with confirm or session creation | OS-05 API tests assert one committed result and one active session |
| A draft names a menu item or order in a different tenant | OS-05 API tests deny reads, references and subscriptions |
| A kitchen user moves a ticket while the waiter reviews a change | OS-07 API tests assert conflict handling and the relevant Preparing warning |
| A terminal ticket is replaced or a table is reused | OS-07 tests preserve the old ticket and verify empty session context |
| Storage or transcription fails after recording | OS-09 and OS-10 checks preserve usable audio or upload state, and complete a typed draft |

Rerun the OS-04 gate after the first-order batch, ticket lifecycle, voice batch and final submission. A failed gate takes precedence over later work. The first submission follows [MVP scope](../../MVP.md); full admin CRUD, fine-grained grants, reporting UI, recording-history UI and fuller Tamil/Kannada support stay in the backlog.
