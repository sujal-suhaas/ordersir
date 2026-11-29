# OrderSir MVP

OrderSir helps new waiters at independent Indian restaurants capture spoken orders and send reviewed, menu-matched tickets to the kitchen. Target one restaurant, with an estimated 5–20 staff and dozens to hundreds of diners per day. These are planning estimates per location.

## Submission gate

- Team-reported deadline is **30 November 2026 EOD IST**. Use the pasted submission checklist. Check the dashboard for the exact cutoff and shared Round 2 brief. The public site lists 29 November for the build. [Scaler × Wispr hackathon](https://hackos.scaler.com/wispr/)
- A fresh clone of the public repository must run with `docker compose up --build` and no `.env` file or vendor keys. Root `docker-compose.yml` publishes port 3000. `GET /` serves OrderSir, and `GET /api/v1/health` returns OK once the database, migrations and seed are ready. Seed demo data on first boot without duplicating it on restarts.
- First screen offers one-tap Waiter, Kitchen and Admin demo entry. Seed a sample Indian menu, tables and staff. Admin can see seeded menu and table data. The public demo uses synthetic restaurant data and is for judging and team role-play.
- Document the one launch command, URL, demo entry, keyless walkthrough and optional provider configuration in the README. Commit a runtime-only `.env.example` with blank provider keys. Keep all real credentials and team identity data out of the public repository and Docker image.
- Deliver a searchable PDF pitch using the [pitch brief](PITCH.md).

## What the team builds first

1. **Waiter starts a session.** Select a table and enter guest count. The server allows one active session per table. Use the waiter's device, with manual and sample-text entry available from the same screen.
2. **Capture an order.** On HTTPS or localhost, record a short clip. On HTTP by IP or when mic access fails, offer audio upload and text entry. Save uploaded audio before transcription. Use Sarvam for speech-to-text, Gemini for structured extraction and Supabase for private audio storage when configured. Use typed or sample text, the deterministic menu parser and local volume storage when their corresponding services are unavailable. Display the active fallback clearly.
3. **Review the draft.** Show transcript and menu items, quantities and instructions. Waiters can fix the transcript, edit the draft and add items manually. Flag unclear speech, off-menu items and ambiguous references. Every unresolved issue needs a waiter decision. The server rejects confirmation until the draft is valid and confirmed by an authorized waiter.
4. **Send and update orders.** Confirmation creates the live kitchen ticket with table, timestamp, items, quantities and instructions. The kitchen advances New → Preparing → Ready → Served. The waiter sees those updates. An additional order or correction creates another reviewable draft for the same session.
5. **Handle corrections.** A confirmed replacement on a New ticket updates the target line and logs one replacement event. For Preparing, require the waiter to acknowledge a warning before applying the change. Highlight the kitchen diff until the kitchen acknowledges it. See the operating defaults below for Ready and Served.
6. **End the session explicitly.** Archive it and discard unresolved drafts. Each new session at a reused table starts with empty context. Every draft and recording belongs to exactly one restaurant and session. No timer ends a session.

### Operating defaults

- **Ready and Served.** Keep the original ticket and offer to create a new reviewed ticket for the replacement.
- **Closing an active table.** Keep the session open while any kitchen ticket is New, Preparing or Ready. Show which tickets remain. After they finish, the waiter can end the session.
- **Demo audio.** Record consenting teammates only. Delete their clips from the actual storage backend after judging and clear any browser upload queue. Use synthetic sample text in the public seed. Validate recording, failure and playback with volunteer clips locally. Limit recorded customer speech to a future pilot with an agreed consent and retention process.

## Build constraints

- Keep the existing stack from [PROMPT.md](../PROMPT.md). One FastAPI app serves the React frontend and API, plus a separate PostgreSQL service. Use the Postgres outbox and WebSocket for committed order changes. On reconnect, reload authoritative kitchen state and recover unacknowledged changes.
- Freeze the waiter and kitchen API contract before parallel work. Scope reads, writes and events by authenticated restaurant, role and applicable session. Confirm in one transaction with an idempotency key and current ticket version. A stale draft must reload for review. Retrying a confirmation must preserve the original result.
- Provide a draft-creation endpoint for typed and sample transcripts that accepts text directly for the active session. A recording ID is required only for audio-derived drafts. Use the same review, validation and confirmation endpoints for all sources. Label the transcript source in the draft response and preserve it on the confirmed order.
- English, Hindi and Telugu are the first parser and menu-alias targets. Start with the scripted phrases and measure them. Tamil and Kannada polish, full admin CRUD, fine-grained permission overrides, reporting UI, recording-history UI and broader pilot operations follow after the submission loop. Core role checks and safe handling of recordings ship with the loop. Payments, inventory and POS integrations are outside the MVP.
- Verify current provider APIs before integration. The live track uses genuine volunteer speech when keys and a supported browser context are available. Label every sample and manual fallback where the waiter uses it.

## Acceptance checks

| Check | Observable result |
| --- | --- |
| Clean startup | From a fresh clone with no `.env`, Compose reaches healthy, port 3000 shows OrderSir and each demo role reaches its screen. |
| Keyless first order | Open Waiter and Kitchen in separate browser contexts. At a seeded table, select the editable sample “two chicken lollipops and one chicken biryani.” Kitchen remains unchanged during review. Confirm once and see exactly one ticket with the right quantities. |
| Changes and acknowledgment | With the ticket Preparing, enter “change the chicken biryani to paneer biryani.” Verify the warning, then confirm. Chicken Lollipop ×2 and Paneer Biryani ×1 remain. History contains one replacement. Kitchen highlight survives reload and clears after acknowledgment. |
| Edge cases | Ambiguity and invalid items block confirmation. Repeated confirmation creates one ticket. A stale draft cannot overwrite a later edit. Another restaurant cannot fetch the order or subscribe to its events. A reused table starts with empty context. |
| Live voice and degraded service | Capture a short volunteer clip, confirm the transcript is editable and complete the same order when keys are present. Deny mic permission or simulate a vendor failure and complete the text path. Exercise the all-keyless configuration separately. |
| Basic resilience | Restart Compose without dropping volumes. Confirm the order and changes remain. Disconnect the kitchen, update a ticket, then reconnect and check the current state. |

During team role-play, run the same scripts once on paper and once with OrderSir. Capture median order-to-kitchen time, wrong or missing items per order, exact changed-item accuracy, fraction of drafts corrected, and how many new users complete an order unaided. Use a small noisy or code-mixed sample for transcript accuracy. Track food waste in a future restaurant pilot. Record sample sizes and actual results, including provider limitations.

Aim for under one second from confirmation to kitchen display on the same network and about six seconds median from stopping a short recording to draft display with keys. Report measured results or mark the target unmeasured.
