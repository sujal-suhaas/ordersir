# OrderSir

From a clean clone, run `docker compose up --build` and open [OrderSir on port 3000](http://localhost:3000). Compose starts PostgreSQL, applies migrations and serves the built React app and FastAPI on the same origin. The database port is private to Compose. No `.env` file or provider key is needed.

Choose **Waiter** for the floor plan, **Kitchen** for the ticket board, or **Admin** for the read-only menu and table catalog. The seeded restaurant has eight tables and 40 dishes. It opens without credentials. To try normal staff sign-in, use one of the following hackathon demo accounts.

| Role | Staff ID | Method | Demo credential |
| --- | --- | --- | --- |
| Waiter | `waiter` | PIN | `1616` |
| Kitchen | `kitchen` | PIN | `4242` |
| Admin | `owner` | Password | `ordersir-demo-owner` |

Set `DEMO_MODE=false` to disable one-tap and seeded demo account access. The sign-in page displays which voice and storage services are configured. See the [ticket ledger](state.md) for implementation progress.

## Try a keyless order

1. Open **Waiter** in one browser window and **Kitchen** in a private window or a second browser. Each role needs its own sign-in cookie.
2. As the waiter, select an available table, enter the guest count and choose **Start session**. Choose **Use sample transcript** and then **Review draft**. You can also type an order or pick dishes from the menu.
3. The sample produces **2 × Chicken Lollipop** and **1 × Chicken Biryani**. Add “Sauce on the side” to the lollipops. The kitchen board stays unchanged while you review. Try typing “one biryani” to see how the waiter resolves an ambiguous dish.
4. Choose **Confirm and send**. The kitchen’s **New** lane shows the table, quantities and instructions. If the confirmation response is lost, retry on the review screen. The server returns the original ticket.

**Change an order.** In Kitchen, choose **Start preparing**. On the same waiter session, enter “change the chicken biryani to paneer biryani” as a typed order. Review the change and acknowledge the Preparing warning. The kitchen shows the old and new dish until a cook acknowledges it. After Ready and Served, the waiter can end the session. Reopening the table starts a fresh session.

## Try a recording

1. Ask a teammate for permission to record a demo order. In an active table session, choose **Start recording**, speak, then choose **Stop recording**. Microphone access works on localhost or HTTPS. **Upload audio**, **Type order** and **Use sample transcript** are available on the same screen.
2. The browser queues the clip on this device and retries with the same key. Open the same table with the same waiter account to resume an interrupted upload. Choose **Discard queued clip** to delete an unsent clip.
3. With no speech key, choose **Load playback** and enter what you hear under **Recording transcript**. With speech configured, check the returned transcript. Choose **Review recorded order**, correct any flagged items and **Confirm and send**. **Correct recording transcript** creates a new version before confirmation.
4. After judging, delete volunteer audio from its storage backend. Find the ID under **Recording details** and call `DELETE /api/v1/recordings/{id}` using an authenticated owner session. The API preserves the transcript history. Clear pending clips on each recording device.

### Optional services

Copy `.env.example` to `.env` to supply optional settings and restart Compose. Keep actual credentials and recordings private. The app accepts WAV, WebM, MP4/M4A, MP3 and Ogg uploads up to 16 MiB. Speech processing supports clips up to three minutes.

| Service | Configuration | Fallback |
| --- | --- | --- |
| Sarvam speech | Set `SARVAM_API_KEY`. The server normalizes audio and transcribes short segments. | Replay the saved audio and type the transcript. |
| Gemini extraction | Set `GEMINI_API_KEY` and optionally `LLM_MODEL`. Proposed items and changes must match the restaurant menu and session. | Local English, Hindi, Telugu and mixed-language menu rules. Clear the key to avoid paid calls. |
| Supabase Storage | Create a **private** bucket, set `SUPABASE_STORAGE_BUCKET` and supply the S3 endpoint, region, access key ID and secret in `.env`. | New uploads use the local Docker volume when remote storage is unavailable. Playback and deletion use the backend that originally stored each clip. |

Provider references: [Sarvam speech](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe), [Gemini structured output](https://ai.google.dev/gemini-api/docs/structured-output), [Supabase S3 credentials](https://supabase.com/docs/guides/storage/s3/authentication).

The [hackathon pitch deck](docs/OrderSir-pitch.pdf) describes the problem, audience, dependencies and pilot plan. In a local two-browser rehearsal, five reviewed orders reached the kitchen in a median of **264 ms** after the waiter clicked Confirm. All five preserved both quantities and the edited instruction. This measurement covers ticket delivery. Speech accuracy, order-taking time versus paper, and restaurant impact still need a volunteer rehearsal and pilot. See the [release ledger](state.md) for verification details.

## Verify the keyless launch

In a fresh clone, run `python scripts/check_launch.py` with Docker Compose, Python 3, Node and npm available and port 3000 free. The runner builds the app, validates the published page and keyless service states, and checks all three roles and waiter PIN sign-in with Playwright. Chromium installs automatically. To use an existing Chrome or Edge installation, set `ORDERSIR_BROWSER_CHANNEL` to `chrome` or `msedge`. The runner leaves the demo running for inspection.

Run these commands at the repository root with Docker Desktop or Docker Engine and Compose v2.

```sh
docker compose config --quiet
docker compose up -d --wait db
docker compose exec -T db pg_isready
docker compose up --build -d --wait
curl -fsS http://localhost:3000/api/v1/health
docker compose ps
```

The health endpoint returns `{"status":"ok"}`. Use `docker compose down` to stop services while preserving volumes.

## Railway deployment

Deploy React, FastAPI and the WebSocket on one Railway app service, with private Railway PostgreSQL. Staff sign-in is the hosted default. The [Railway guide](docs/RAILWAY.md) covers enabling the public judge demo, provisioning staff and adding optional provider variables.

## Local development

- **API.** From `apps/api`, use Python 3.12 and uv. Run `uv sync --frozen`, `uv run ruff check .` and `uv run pytest`. For migrations set `DATABASE_URL` to a disposable PostgreSQL database and run `uv run alembic upgrade head`. For the Compose database use `docker compose exec app alembic current` from the root.
- **Web.** From `apps/web`, use Node 22.16+ and npm. Run `npm ci`, `npm run generate:api`, `npm run typecheck`, `npm run lint` and `npm run build`. The generated API types are committed. Regenerate after contract changes. `npm run dev` proxies API and WebSocket requests to the packaged server on port 3000.
- **Browser checks.** From `apps/web`, install Chromium with `npx playwright install chromium` and run `npm run test:e2e -- --workers=1` with the app running. The default uses isolated fixtures. On a fresh disposable Compose database, set `ORDERSIR_E2E_MODE=live` and run the same command to exercise staff entry, confirmed orders, kitchen amendments and voice capture. The suite opens tables and stores synthetic audio. `ORDERSIR_TEST_URL` selects another local deployment.
- **Contracts.** [OpenAPI](contracts/v1.openapi.json) defines HTTP payloads plus the site-root WebSocket handshake and events. Resolve example files relative to the spec. The API contract tests validate examples, and the web client consumes the generated types using `openapi-fetch`.

## Where code lives

| Directory | Owns |
| --- | --- |
| `apps/api/app/identity` | Authentication, principals, role and tenant boundaries |
| `apps/api/app/service` | Table sessions, drafts, ticket confirmation, history and real-time delivery |
| `apps/api/app/voice` | Audio processing, provider adapters and proposals for waiter review |
| `apps/web/src/features` | Entry screens and restaurant workflows |
| `apps/web/src/shared` | Typed API client and reusable UI |
| `contracts`, `eval` | API examples and multilingual evaluation cases |

Start each new implementation session with [state.md](state.md).
