import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

app = FastAPI(title="OrderSir")
engine = create_engine(os.environ["DATABASE_URL"], pool_pre_ping=True)
web = Path(__file__).resolve().parents[1] / "static"


@app.get("/api/v1/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=503,
            content={
                "code": "database_unavailable",
                "message": "Database unavailable",
                "field_errors": {},
            },
        )
    return {"status": "ok"}


if web.is_dir():
    app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

    @app.get("/")
    def index():
        return FileResponse(web / "index.html")
