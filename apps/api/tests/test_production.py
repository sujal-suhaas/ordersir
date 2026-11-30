import pytest
from sqlalchemy import func, select
from starlette.websockets import WebSocketDisconnect
from test_demo_access import API, bearer, demo, start

from app.db import restaurants, users


@pytest.mark.parametrize("production_flag", ["APP_ENV", "RAILWAY_ENVIRONMENT_ID"])
def test_hosted_mode_ignores_demo_flags_and_requires_staff(database, monkeypatch, production_flag):
    with start(database) as client:
        previous = demo(client, "admin")
        refresh = client.cookies["ordersir_refresh"]

    monkeypatch.setenv(production_flag, "production")
    with start(database, base_url="https://ordersir.example") as client:
        assert client.get(f"{API}/health").status_code == 200
        assert client.get(f"{API}/config").json()["demo_mode"] is False
        assert client.get("/docs").status_code == 404
        assert client.get("/openapi.json").status_code == 404
        assert client.post(f"{API}/auth/demo-login", json={"role": "admin"}).status_code in {
            403,
            404,
        }
        assert (
            client.post(
                f"{API}/auth/login", json={"identifier": "owner", "password": "ordersir-demo-owner"}
            ).status_code
            == 401
        )
        client.cookies.set("ordersir_refresh", refresh)
        assert client.post(f"{API}/auth/refresh").status_code == 401
        assert client.get(f"{API}/tables", headers=bearer(previous)).status_code == 401
        for path in (
            "/tables",
            "/menu/items",
            "/kitchen/orders",
            "/events?after_seq=0",
            "/recordings/00000000-0000-4000-8000-000000000001/audio",
        ):
            assert client.get(API + path).status_code == 401
        with client.websocket_connect(
            "wss://ordersir.example/ws", headers={"Origin": "https://ordersir.example"}
        ) as ws:
            ws.send_json({"type": "authenticate", "access_token": previous["access_token"]})
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
            assert exc.value.code == 1008


def test_hosted_demo_opt_in_seeds_roles_and_preserves_authorization(database, monkeypatch):
    monkeypatch.setenv("RAILWAY_ENVIRONMENT_ID", "judge-demo")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("SEED_DEMO_DATA", "false")
    monkeypatch.setenv("HOSTED_DEMO_MODE", "true")
    with start(database, base_url="https://ordersir.example") as client:
        assert client.get(f"{API}/config").json()["demo_mode"] is True
        assert client.get("/docs").status_code == 404
        assert client.get(f"{API}/tables").status_code == 401
        waiter = demo(client, "waiter")
        assert next(
            cookie for cookie in client.cookies.jar if cookie.name == "ordersir_refresh"
        ).secure
        assert len(client.get(f"{API}/tables", headers=bearer(waiter)).json()["tables"]) == 8
        assert client.get(f"{API}/kitchen/orders", headers=bearer(waiter)).status_code == 403
        kitchen = demo(client, "kitchen")
        assert client.get(f"{API}/kitchen/orders", headers=bearer(kitchen)).status_code == 200
        assert client.get(f"{API}/tables", headers=bearer(kitchen)).status_code == 403
        owner = demo(client, "admin")
        assert len(client.get(f"{API}/menu/items", headers=bearer(owner)).json()["items"]) == 40
        refresh = client.cookies["ordersir_refresh"]

    monkeypatch.delenv("HOSTED_DEMO_MODE")
    with start(database, base_url="https://ordersir.example") as client:
        assert client.get(f"{API}/config").json()["demo_mode"] is False
        assert client.get(f"{API}/tables", headers=bearer(owner)).status_code == 401
        client.cookies.set("ordersir_refresh", refresh)
        assert client.post(f"{API}/auth/refresh").status_code == 401


def test_fresh_production_provisions_real_staff(database, monkeypatch, capsys):
    from app.identity import provision

    monkeypatch.setenv("APP_ENV", "production")
    with start(database, base_url="https://ordersir.example") as client:
        with database.connect() as conn:
            assert conn.scalar(select(func.count()).select_from(users)) == 0
        provision.main(["restaurant", "Production Kitchen", "--starter-catalog"])
        with database.connect() as conn:
            restaurant = conn.scalar(select(restaurants.c.id))
        assert str(restaurant) in capsys.readouterr().out

        def add(role, credential):
            monkeypatch.setattr(provision, "getpass", lambda _: credential)
            provision.main(["staff", str(restaurant), role + "-test", role, role.title()])

        add("owner", "new-owner-test-password")
        add("waiter", "63429021")
        add("kitchen", "82130497")
        for role, field, secret in (
            ("owner", "password", "new-owner-test-password"),
            ("waiter", "pin", "63429021"),
            ("kitchen", "pin", "82130497"),
        ):
            signed = client.post(
                f"{API}/auth/login", json={"identifier": role + "-test", field: secret}
            )
            assert signed.status_code == 200
            assert "Secure" in signed.headers["set-cookie"]
            assert "HttpOnly" in signed.headers["set-cookie"]
            headers = bearer(signed.json())
            tables = client.get(f"{API}/tables", headers=headers)
            kitchen = client.get(f"{API}/kitchen/orders", headers=headers)
            if role == "kitchen":
                assert (tables.status_code, kitchen.status_code) == (403, 200)
            elif role == "waiter":
                assert (tables.status_code, kitchen.status_code) == (200, 403)
                assert tables.json()["tables"]
                assert client.get(f"{API}/menu/items", headers=headers).json()["items"]
            else:
                assert (tables.status_code, kitchen.status_code) == (200, 200)
            assert client.post(f"{API}/auth/logout").status_code == 204


def test_railway_postgres_url_uses_installed_driver(monkeypatch):
    from app.db import database_url

    monkeypatch.setenv("DATABASE_URL", "postgresql://user:password@postgres.railway.internal/db")
    assert database_url().drivername == "postgresql+psycopg"
