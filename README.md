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

This walkthrough uses local menu rules for English, Hindi, Telugu and mixed-language text. Microphone capture and cloud transcription are planned in OS-09/10. The optional settings in `.env.example` reserve configuration for speech, extraction and private storage.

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
- **Browser checks.** From `apps/web`, install Chromium using `npx playwright install chromium` and run `npm run test:e2e` with the app running. The default uses isolated contract fixtures. For live acceptance, use a fresh disposable Compose database, set `ORDERSIR_E2E_MODE=live`, then run the entry suite followed by `npm run test:e2e -- first-ticket.spec.ts`. The latter opens three table sessions and sends a real demo ticket. Set `ORDERSIR_TEST_URL` to use another local deployment.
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
