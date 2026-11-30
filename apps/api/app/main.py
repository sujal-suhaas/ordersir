import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError

from app.db import settings
from app.errors import ApiError, handle_error, handle_validation
from app.identity.auth import router as auth_router
from app.service.catalog import router as catalog_router
from app.service.order_routes import router as order_router
from app.service.orders import OrderDraftService
from app.service.realtime import OutboxWakeup
from app.service.realtime import router as realtime_router
from app.service.seed import bootstrap
from app.voice.rules import RulesExtractor


def enabled(name):
    return os.getenv(name, "true").strip().lower() in {"1", "true", "yes", "on"}


def fallback(backend, *keys):
    configured = all(os.getenv(k, "").strip() for k in keys)
    return {
        "active_backend": backend,
        "provider_status": "unavailable" if configured else "key_missing",
    }


def create_app(database_url: str | None = None, static_dir: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = create_engine(
            database_url or os.environ["DATABASE_URL"], pool_pre_ping=True
        )
        app.state.demo = enabled("DEMO_MODE")
        try:
            app.state.secret = bootstrap(
                app.state.engine, app.state.demo, enabled("SEED_DEMO_DATA")
            )
            app.state.drafts = OrderDraftService(app.state.engine, RulesExtractor())
            app.state.outbox_wakeup = OutboxWakeup()
            yield
        finally:
            app.state.engine.dispose()

    app = FastAPI(title="OrderSir", lifespan=lifespan)
    app.add_exception_handler(ApiError, handle_error)
    app.add_exception_handler(RequestValidationError, handle_validation)
    app.include_router(auth_router)
    app.include_router(catalog_router)
    app.include_router(order_router)
    app.include_router(realtime_router)

    @app.get("/api/v1/health")
    def health(request: Request):
        try:
            with request.app.state.engine.connect() as conn:
                ready = conn.scalar(select(settings.c.key).where(settings.c.key == "jwt_secret"))
        except SQLAlchemyError:
            ready = None
        if not ready:
            raise ApiError(503, "database_unavailable", "Database unavailable")
        return {"status": "ok"}

    @app.get("/api/v1/config")
    def config(request: Request):
        return {
            "demo_mode": request.app.state.demo,
            "speech": fallback("manual", "SARVAM_API_KEY"),
            "extraction": fallback("rules", "GEMINI_API_KEY"),
            "storage": fallback(
                "local",
                "SUPABASE_S3_ENDPOINT",
                "SUPABASE_S3_REGION",
                "SUPABASE_S3_ACCESS_KEY_ID",
                "SUPABASE_S3_SECRET_ACCESS_KEY",
            ),
        }

    web = Path(static_dir) if static_dir else Path(__file__).resolve().parents[1] / "static"
    if (web / "index.html").is_file():
        if (web / "assets").is_dir():
            app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

        @app.get("/", include_in_schema=False)
        @app.get("/waiter", include_in_schema=False)
        @app.get("/waiter/{page:path}", include_in_schema=False)
        @app.get("/admin", include_in_schema=False)
        @app.get("/admin/{page:path}", include_in_schema=False)
        @app.get("/kitchen", include_in_schema=False)
        @app.get("/kitchen/{page:path}", include_in_schema=False)
        def index():
            return FileResponse(web / "index.html")

    return app


app = create_app()
