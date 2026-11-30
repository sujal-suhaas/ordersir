"""OS-02 HTTP acceptance tests. Supply a PostgreSQL URL with CREATEDB permission."""

import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url

from alembic import command
from app import db

API = "/api/v1"
API_ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((API_ROOT.parents[1] / "contracts" / "v1.openapi.json").read_text("utf-8"))
COOKIE = "ordersir_refresh"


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


def start(database, static_dir=None, **kwargs):
    from app.main import create_app

    return TestClient(
        create_app(
            database_url=database.url.render_as_string(hide_password=False), static_dir=static_dir
        ),
        **kwargs,
    )


def checked(response, schema, status=200):
    assert response.status_code == status, response.text
    body = response.json()
    validator = Draft202012Validator(
        {"components": SPEC["components"], "$ref": f"#/components/schemas/{schema}"},
        format_checker=FormatChecker(),
    )
    validator.validate(body)
    return body


def demo(client, role):
    return checked(client.post(f"{API}/auth/demo-login", json={"role": role}), "AuthSession")


def bearer(session):
    return {"Authorization": "Bearer " + session["access_token"]}


def test_cold_start_and_three_role_journeys(database):
    with start(database) as client:
        assert checked(client.get(f"{API}/health"), "Health") == {"status": "ok"}
        config = checked(client.get(f"{API}/config"), "ServiceConfig")
        fixture = API_ROOT.parents[1] / "contracts/fixtures/keyless-config.json"
        assert config == json.loads(fixture.read_text("utf-8"))
        for route in ("menu/items", "tables", "kitchen/orders"):
            checked(client.get(f"{API}/{route}"), "ApiError", 401)
        for role, principal in (("admin", "owner"), ("waiter", "waiter"), ("kitchen", "kitchen")):
            auth = demo(client, role)
            assert auth["principal"]["role"] == principal
            headers = bearer(auth)
            if role == "kitchen":
                for route in ("menu/items", "tables"):
                    checked(client.get(f"{API}/{route}", headers=headers), "ApiError", 403)
                queue = checked(
                    client.get(f"{API}/kitchen/orders", headers=headers), "KitchenQueue"
                )
                assert queue["tickets"] == []
            else:
                menu = checked(client.get(f"{API}/menu/items", headers=headers), "MenuList")
                tables = checked(client.get(f"{API}/tables", headers=headers), "TableList")
                assert len(menu["items"]) >= 40
                assert len(tables["tables"]) >= 8
                assert {"Chicken Lollipop", "Chicken Biryani", "Paneer Biryani"} <= {
                    item["name"] for item in menu["items"]
                }


def test_packaged_frontend_served_on_same_origin(database, tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "entry.js").write_text("window.orderSir = true;", encoding="utf-8")
    (tmp_path / "index.html").write_text("<title>OrderSir SPA mount</title>", encoding="utf-8")
    with start(database, static_dir=tmp_path) as client:
        for route in ("/", "/waiter", "/kitchen", "/admin"):
            page = client.get(route)
            assert page.status_code == 200
            assert "text/html" in page.headers["content-type"]
            assert "OrderSir SPA mount" in page.text
        asset = client.get("/assets/entry.js")
        assert asset.status_code == 200 and asset.text == "window.orderSir = true;"
        assert client.get("/api/v1/unknown").status_code == 404


@pytest.mark.parametrize(
    ("identifier", "kind", "value", "role"),
    [
        ("owner", "password", "ordersir-demo-owner", "owner"),
        ("waiter", "pin", "1616", "waiter"),
        ("kitchen", "pin", "4242", "kitchen"),
    ],
)
def test_normal_login_and_credential_type(database, identifier, kind, value, role):
    other = "password" if kind == "pin" else "pin"
    with start(database) as client:
        checked(
            client.post(f"{API}/auth/login", json={"identifier": identifier, other: value}),
            "ApiError",
            401,
        )
        session = checked(
            client.post(f"{API}/auth/login", json={"identifier": identifier, kind: value}),
            "AuthSession",
        )
        assert session["principal"]["role"] == role


def test_refresh_cookie_rotation_and_logout(database):
    with start(database, base_url="https://testserver") as client:
        response = client.post(f"{API}/auth/demo-login", json={"role": "admin"})
        previous = checked(response, "AuthSession")
        cookie = response.headers["set-cookie"].lower()
        assert all(
            attr in cookie for attr in ("httponly", "samesite=", "secure", "path=/api/v1/auth")
        )
        first = client.cookies[COOKIE]
        renewed = checked(client.post(f"{API}/auth/refresh"), "AuthSession")
        second = client.cookies[COOKIE]
        assert first != second and renewed["principal"] == previous["principal"]
        checked(
            client.post(f"{API}/auth/refresh", headers={"Cookie": f"{COOKIE}={first}"}),
            "ApiError",
            401,
        )
        assert client.post(f"{API}/auth/logout").status_code == 204
        assert COOKIE not in client.cookies
        checked(
            client.post(f"{API}/auth/refresh", headers={"Cookie": f"{COOKIE}={second}"}),
            "ApiError",
            401,
        )


def test_seed_and_generated_signing_secret_survive_restart(database):
    def counts():
        with database.connect() as conn:
            return tuple(
                conn.scalar(select(func.count()).select_from(table))
                for table in (db.restaurants, db.users, db.menu_items, db.restaurant_tables)
            )

    with start(database) as client:
        first = demo(client, "waiter")
        expected = counts()
        table_rows = client.get(f"{API}/tables", headers=bearer(first)).json()
    command.upgrade(Config(str(API_ROOT / "alembic.ini")), "head")
    with start(database) as client:
        assert counts() == expected
        assert (
            checked(client.get(f"{API}/tables", headers=bearer(first)), "TableList") == table_rows
        )
        assert demo(client, "waiter")["principal"] == first["principal"]


def test_tenants_only_read_their_own_catalog_and_tables(database):
    from app.identity.auth import hash_secret

    with start(database) as client:
        owner = demo(client, "admin")
        other = uuid4()
        with database.begin() as conn:
            conn.execute(db.restaurants.insert().values(id=other, name="Second restaurant"))
            conn.execute(
                db.users.insert().values(
                    id=uuid4(),
                    restaurant_id=other,
                    identifier="second-owner",
                    name="Second owner",
                    role="owner",
                    credential_hash=hash_secret("private-test-password"),
                )
            )
            conn.execute(
                db.menu_items.insert().values(
                    id=uuid4(),
                    restaurant_id=other,
                    names={"en": "Second tea", "hi": "चाय", "te": "టీ"},
                    aliases=[],
                    category="Drinks",
                    price_paise=9000,
                    available=True,
                )
            )
            conn.execute(
                db.restaurant_tables.insert().values(
                    id=uuid4(),
                    restaurant_id=other,
                    label="Second table",
                    capacity=2,
                )
            )
        second = checked(
            client.post(
                f"{API}/auth/login",
                json={
                    "identifier": "second-owner",
                    "password": "private-test-password",
                },
            ),
            "AuthSession",
        )
        assert second["principal"]["restaurant_id"] == str(other)
        for path, key, label, marker in (
            ("tables", "tables", "label", "Second table"),
            ("menu/items", "items", "name", "Second tea"),
        ):
            own_rows = client.get(f"{API}/{path}", headers=bearer(second)).json()[key]
            assert [row[label] for row in own_rows] == [marker]
            original_rows = client.get(f"{API}/{path}", headers=bearer(owner)).json()[key]
            assert original_rows and marker not in {row[label] for row in original_rows}


def test_demo_disabled_on_clean_and_reused_database(database, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    with start(database) as client:
        assert not checked(client.get(f"{API}/config"), "ServiceConfig")["demo_mode"]
        with database.connect() as conn:
            assert conn.scalar(text("SELECT count(*) FROM users WHERE is_demo")) == 0
        assert client.post(f"{API}/auth/demo-login", json={"role": "admin"}).status_code in {
            403,
            404,
        }
    monkeypatch.setenv("DEMO_MODE", "true")
    with start(database) as client:
        auth = demo(client, "admin")
        refresh = client.cookies[COOKIE]
    monkeypatch.setenv("DEMO_MODE", "false")
    with start(database) as client:
        assert client.post(f"{API}/auth/demo-login", json={"role": "admin"}).status_code in {
            403,
            404,
        }
        assert client.post(
            f"{API}/auth/login",
            json={
                "identifier": "owner",
                "password": "ordersir-demo-owner",
            },
        ).status_code in {401, 403}
        assert client.get(f"{API}/tables", headers=bearer(auth)).status_code in {401, 403}
        assert client.post(
            f"{API}/auth/refresh", headers={"Cookie": f"{COOKIE}={refresh}"}
        ).status_code in {401, 403}


def test_repeated_invalid_staff_pin_is_rate_limited(database):
    with start(database) as client:
        for _ in range(20):
            attempt = client.post(f"{API}/auth/login", json={"identifier": "waiter", "pin": "0000"})
            if attempt.status_code == 429:
                break
            checked(attempt, "ApiError", 401)
        checked(attempt, "ApiError", 429)
