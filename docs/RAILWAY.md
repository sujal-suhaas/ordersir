# Deploy OrderSir on Railway

Use one Railway app service for React, FastAPI and the kitchen WebSocket. Railway PostgreSQL is a separate private service. Point browsers at the app's generated HTTPS domain.

## Create the services

1. Create a Railway project and add PostgreSQL. Keep the database on the private network. Add an app service from [sujal-suhaas/ordersir](https://github.com/sujal-suhaas/ordersir). Use the repository root and its Dockerfile. The container applies database migrations and listens on Railway's `PORT`.
2. In the **app service** Variables tab, add the baseline variables below. Use the actual PostgreSQL service name in the database reference. Add a volume mounted at `/data/audio` if recordings must survive deploys while using local storage. For that volume, Railway documents setting `RAILWAY_RUN_UID=0` so the app can write to the mount.
3. In the app service settings, set the health check path to `/api/v1/health`, keep one replica, and generate a public domain. Allow the service to deploy after staging variables.

```dotenv
APP_ENV=production
DEMO_MODE=false
SEED_DEMO_DATA=false
DATABASE_URL=${{Postgres.DATABASE_URL}}
```

Railway deployments default to staff-only sign-in. The same production mode can be tested locally by setting `APP_ENV=production`. Regular `docker compose up --build` still starts the local demo.

## Enable the hosted judge demo

Set `HOSTED_DEMO_MODE=true` in the app service's Railway variables and apply the change. The app seeds the sample restaurant and shows one-tap Waiter, Kitchen and Admin entry. Each role signs in to the shared sample restaurant and uses the same role and restaurant checks as staff accounts. Use synthetic data in this public demo. Set `HOSTED_DEMO_MODE=false` and redeploy to return to staff-only access. Startup revokes existing demo sessions when demo access is disabled.

[Railway Dockerfile builds](https://docs.railway.com/builds/dockerfiles) · [Railway PostgreSQL](https://docs.railway.com/databases/postgresql) · [Railway volumes](https://docs.railway.com/volumes)

## Add staff and a catalog

Open an interactive shell on the app service using `railway ssh --service <app-service-name>`. Then run:

```sh
cd /opt/ordersir
python -m app.identity.provision restaurant "Your Restaurant" --starter-catalog
python -m app.identity.provision staff RESTAURANT_ID owner-01 owner "Restaurant Owner"
python -m app.identity.provision staff RESTAURANT_ID waiter-01 waiter "Waiter"
python -m app.identity.provision staff RESTAURANT_ID kitchen-01 kitchen "Kitchen Staff"
```

Replace `RESTAURANT_ID` with the UUID printed by the first command. The starter catalog loads the sample dishes and eight tables. Use separate credentials for each staff member. Enter them at the hidden prompts. Owners and managers use passwords of at least 16 characters. Waiters and kitchen staff use 8–12 digit PINs. Staff IDs are case-insensitive and unique across the deployment.

## Add provider credentials when ready

Set the values in **app service → Variables** and apply the staged changes. The public repository and Docker image use no real credentials.

| Variable | Purpose |
| --- | --- |
| `JWT_SECRET` | Optional stable signing secret of at least 32 random bytes. PostgreSQL holds the generated key until this is set. Open tabs may need to refresh or sign in again after rotation. |
| `SARVAM_API_KEY` | Automatic speech transcription. Waiters can type the transcript while this is unset. |
| `GEMINI_API_KEY`, `LLM_MODEL` | Optional model-based extraction. Menu rules work without them. |
| `SUPABASE_S3_ENDPOINT`, `SUPABASE_S3_REGION`, `SUPABASE_S3_ACCESS_KEY_ID`, `SUPABASE_S3_SECRET_ACCESS_KEY`, `SUPABASE_STORAGE_BUCKET` | Private recording storage. Create the private bucket before adding these settings. Existing recordings remain on their original storage backend. |

## Check the deployment

- The HTTPS landing page shows staff sign-in. `GET /api/v1/health` reports readiness and `GET /api/v1/config` reports `demo_mode: false`.
- Use separate browser contexts to sign in as waiter and kitchen. A standalone request to `/api/v1/tables` requires authentication, and a waiter account receives a forbidden response from the kitchen queue endpoint.
- Confirm a typed order and check that the kitchen receives the ticket live. If provider variables are set, run a separate test with a consented recording and delete it through the owner endpoint.
