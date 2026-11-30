# OrderSir

From a clean clone, run `docker compose up --build` and open [OrderSir on port 3000](http://localhost:3000). Compose starts PostgreSQL, applies migrations and serves the built React app and FastAPI on the same origin. The database port is private to Compose. No `.env` file or provider key is needed.

**Scaffold milestone (OS-01).** The root page displays OrderSir and `/api/v1/health` checks the database. User-facing demo logins and seeded role screens land in OS-02 and OS-03. OS-04 qualifies the full keyless launch. See the [ticket ledger](state.md) for progress.

When the order workflow lands, the waiter can enter a sample or typed transcript, review the draft and send it to the kitchen using the built-in parser. For live speech, Gemini extraction and private remote storage, copy `.env.example` to `.env` and fill in only the corresponding Sarvam, Gemini or Supabase settings. The local recording volume is the fallback for private storage. The intended demo roles are Waiter, Kitchen and Admin.

## Verify this scaffold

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
- **Browser checks.** From `apps/web`, install Chromium using `npx playwright install chromium`. As each UI ticket adds its specs, run `npm run test:e2e -- <ticket-file>.spec.ts` against the packaged app. Fixture checks intercept specific endpoints with examples from `contracts/fixtures`. Live checks use separate browser contexts on the same running server. Set `ORDERSIR_TEST_URL` to test another local deployment.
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
