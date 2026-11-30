# OrderSir

From a clean clone, run `docker compose up --build` and open [OrderSir on port 3000](http://localhost:3000). Compose starts PostgreSQL, applies migrations and serves the built React app and FastAPI on the same origin. The database port is private to Compose. No `.env` file or provider key is needed.

Choose **Waiter** for the floor plan, **Kitchen** for the ticket board, or **Admin** for the read-only menu and table catalog. The seeded restaurant has eight tables and 40 dishes. It opens without credentials. To try normal staff sign-in, use one of the following hackathon demo accounts.

| Role | Staff ID | Method | Demo credential |
| --- | --- | --- | --- |
| Waiter | `waiter` | PIN | `1616` |
| Kitchen | `kitchen` | PIN | `4242` |
| Admin | `owner` | Password | `ordersir-demo-owner` |

Set `DEMO_MODE=false` to disable one-tap and seeded demo account access. The sign-in page displays which voice and storage services are configured. See the [ticket ledger](state.md) for implementation progress.

Order capture, draft review and live kitchen updates are scheduled after role entry. Configuration for those integrations lives in `.env.example`. Copy it to `.env` to set `SARVAM_API_KEY` for speech, `GEMINI_API_KEY` for extraction and the `SUPABASE_S3_*` settings for private remote storage. At this milestone, configured providers report unavailable until their adapters ship.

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

## Local development

- **API.** From `apps/api`, use Python 3.12 and uv. Run `uv sync --frozen`, `uv run ruff check .` and `uv run pytest`. For migrations set `DATABASE_URL` to a disposable PostgreSQL database and run `uv run alembic upgrade head`. For the Compose database use `docker compose exec app alembic current` from the root.
- **Web.** From `apps/web`, use Node 22.16+ and npm. Run `npm ci`, `npm run generate:api`, `npm run typecheck`, `npm run lint` and `npm run build`. The generated API types are committed. Regenerate after contract changes. `npm run dev` proxies API and WebSocket requests to the packaged server on port 3000.
- **Browser checks.** From `apps/web`, install Chromium using `npx playwright install chromium` and run `npm run test:e2e -- demo-entry.spec.ts` with the app running. By default the entry checks use shared contract fixtures. Set `ORDERSIR_E2E_MODE=live` to test actual API sessions. Set `ORDERSIR_TEST_URL` to use another local deployment.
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
