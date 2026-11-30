import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from alembic import command

API_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def database(monkeypatch):
    base = os.environ.get("ORDERSIR_TEST_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not base:
        pytest.skip("Set ORDERSIR_TEST_DATABASE_URL to exercise OS-02 against PostgreSQL")
    url = make_url(base)
    assert url.get_backend_name() == "postgresql"
    name = f"ordersir_test_{uuid4().hex}"
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.exec_driver_sql(f'CREATE DATABASE "{name}"')
    test_url = url.set(database=name).render_as_string(hide_password=False)
    engine = create_engine(test_url)
    try:
        monkeypatch.setenv("DATABASE_URL", test_url)
        monkeypatch.setenv("DEMO_MODE", "true")
        monkeypatch.setenv("SEED_DEMO_DATA", "true")
        for variable in (
            "JWT_SECRET",
            "SARVAM_API_KEY",
            "GEMINI_API_KEY",
            "SUPABASE_S3_ENDPOINT",
            "SUPABASE_S3_ACCESS_KEY_ID",
            "SUPABASE_S3_SECRET_ACCESS_KEY",
        ):
            monkeypatch.delenv(variable, raising=False)
        command.upgrade(Config(str(API_ROOT / "alembic.ini")), "head")
        yield engine
    finally:
        engine.dispose()
        with admin.connect() as conn:
            conn.exec_driver_sql(f'DROP DATABASE "{name}" WITH (FORCE)')
        admin.dispose()
