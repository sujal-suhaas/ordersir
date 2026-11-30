import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError

from app.db import database_url as configured_database_url
from app.db import settings
from app.errors import ApiError, handle_error, handle_validation
from app.identity.auth import router as auth_router
from app.service.catalog import router as catalog_router
from app.service.order_routes import router as order_router
from app.service.orders import OrderDraftService
from app.service.realtime import OutboxWakeup
from app.service.realtime import router as realtime_router
from app.service.seed import bootstrap
from app.voice.recordings import Voice
from app.voice.recordings import router as voice_router


def enabled(name, default="true"):
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


def create_app(database_url: str | None = None, static_dir: Path | None = None) -> FastAPI:
    production = os.getenv("APP_ENV", "").strip().lower() == "production" or bool(
        os.getenv("RAILWAY_ENVIRONMENT_ID")
    )
    hosted_demo = production and enabled("HOSTED_DEMO_MODE", default="false")

    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = create_engine(configured_database_url(database_url), pool_pre_ping=True)
        app.state.production = production
        app.state.demo = hosted_demo or (not production and enabled("DEMO_MODE"))
        try:
            app.state.secret = bootstrap(
                app.state.engine, app.state.demo, hosted_demo or enabled("SEED_DEMO_DATA")
            )
            app.state.voice = Voice(app)
            app.state.drafts = OrderDraftService(app.state.engine, app.state.voice.extractor)
            app.state.outbox_wakeup = OutboxWakeup()
            app.state.voice.start()
            try:
                yield
            finally:
                await app.state.voice.stop()
        finally:
            app.state.engine.dispose()

    app = FastAPI(
        title="OrderSir", lifespan=lifespan, openapi_url=None if production else "/openapi.json"
    )
    app.add_exception_handler(ApiError, handle_error)
    app.add_exception_handler(RequestValidationError, handle_validation)
    app.include_router(auth_router)
    app.include_router(catalog_router)
    app.include_router(order_router)
    app.include_router(realtime_router)
    app.include_router(voice_router)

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
    def config(request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        return {
            "demo_mode": request.app.state.demo,
            **request.app.state.voice.status(),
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
