"""Exercise the first reviewed order through real HTTP and PostgreSQL transactions."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from test_demo_access import API, bearer, checked, demo, start


def create_session(client, headers):
    table = client.get(f"{API}/tables", headers=headers).json()["tables"][0]
    return checked(
        client.post(
            f"{API}/tables/{table['id']}/sessions", headers=headers, json={"guest_count": 3}
        ),
        "TableSession",
        201,
    )


def test_first_reviewed_order(database):
    with start(database) as client:
        waiter = bearer(demo(client, "waiter"))
        kitchen = bearer(demo(client, "kitchen"))
        session = create_session(client, waiter)
        assert (
            client.get(f"{API}/tables", headers=waiter).json()["tables"][0]["active_session_id"]
            == session["id"]
        )
        draft = checked(
            client.post(
                f"{API}/sessions/{session['id']}/drafts",
                headers=waiter,
                json={"source": "sample", "text": "two chicken lollipops and one chicken biryani"},
            ),
            "Draft",
            201,
        )
        assert draft["issues"] == [] and [op["quantity"] for op in draft["operations"]] == [2, 1]
        assert client.get(f"{API}/kitchen/orders", headers=kitchen).json()["tickets"] == []
        url = f"{API}/drafts/{draft['id']}"
        ops = draft["operations"]
        ops[0]["instructions"] = "extra spicy"
        edited = checked(
            client.patch(
                url,
                headers=waiter,
                json={"revision": 1, "operations": ops, "resolved_issue_ids": []},
            ),
            "Draft",
        )
        checked(
            client.patch(url, headers=waiter, json={"revision": 1, "text": "one coffee"}),
            "ConflictError",
            409,
        )
        confirm = {"revision": edited["revision"], "acknowledge_preparing_change": False}
        hdr = {**waiter, "Idempotency-Key": "submit-1"}
        with ThreadPoolExecutor(2) as pool:
            receipts = list(
                pool.map(
                    lambda _: checked(
                        client.post(url + "/confirm", headers=hdr, json=confirm), "ConfirmedTickets"
                    ),
                    range(2),
                )
            )
        assert receipts[0] == receipts[1]
        queue = checked(client.get(f"{API}/kitchen/orders", headers=kitchen), "KitchenQueue")
        assert len(queue["tickets"]) == 1
        ticket = queue["tickets"][0]
        assert ticket["id"] == receipts[0]["tickets"][0]["id"]
        assert ticket["source"] == "sample" and ticket["table_id"] == session["table_id"]
        assert [(i["name"], i["quantity"], i["instructions"]) for i in ticket["items"]] == [
            ("Chicken Lollipop", 2, "extra spicy"),
            ("Chicken Biryani", 1, ""),
        ]
        replay = checked(client.get(f"{API}/events?after_seq=0", headers=kitchen), "EventPage")
        assert [e["type"] for e in replay["events"]] == ["order.created"]
        assert replay["events"][0]["seq"] == queue["last_seq"]
        checked(
            client.post(url + "/confirm", headers=hdr, json={**confirm, "revision": 5}),
            "ConflictError",
            409,
        )
        checked(
            client.post(
                url + "/confirm", headers={**waiter, "Idempotency-Key": "another"}, json=confirm
            ),
            "ConflictError",
            409,
        )
        assert (
            len(client.get(f"{API}/sessions/{session['id']}", headers=waiter).json()["tickets"])
            == 1
        )


def test_concurrent_starts_and_unresolved_draft(database):
    with start(database) as client:
        who = bearer(demo(client, "waiter"))
        table = client.get(f"{API}/tables", headers=who).json()["tables"][0]
        checked(
            client.post(
                f"{API}/tables/{table['id']}/sessions", headers=who, json={"guest_count": 2**31}
            ),
            "ApiError",
            422,
        )
        with ThreadPoolExecutor(2) as pool:
            results = list(
                pool.map(
                    lambda _: client.post(
                        f"{API}/tables/{table['id']}/sessions", headers=who, json={"guest_count": 2}
                    ),
                    range(2),
                )
            )
        assert sorted(r.status_code for r in results) == [201, 409]
        session = next(r.json() for r in results if r.status_code == 201)
        checked(next(r for r in results if r.status_code == 409), "ConflictError", 409)
        d = checked(
            client.post(
                f"{API}/sessions/{session['id']}/drafts",
                headers=who,
                json={"source": "typed", "text": "one unicorn stew"},
            ),
            "Draft",
            201,
        )
        assert d["issues"]
        checked(
            client.post(
                f"{API}/drafts/{d['id']}/confirm",
                headers={**who, "Idempotency-Key": "blocked"},
                json={"revision": 1, "acknowledge_preparing_change": False},
            ),
            "ApiError",
            422,
        )
        checked(
            client.patch(
                f"{API}/drafts/{d['id']}",
                headers=who,
                json={
                    "revision": 1,
                    "operations": [
                        {
                            "type": "add_item",
                            "menu_item_id": str(uuid4()),
                            "quantity": 1,
                            "instructions": "",
                        }
                    ],
                    "resolved_issue_ids": [d["issues"][0]["id"]],
                },
            ),
            "ApiError",
            422,
        )


def test_manual_orders_and_tenant_event_isolation(database):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    from app import db
    from app.identity.auth import hash_secret

    with start(database) as client:
        waiter = bearer(demo(client, "waiter"))
        first = create_session(client, waiter)
        other = uuid4()
        table, item = uuid4(), uuid4()
        with database.begin() as conn:
            conn.execute(db.restaurants.insert().values(id=other, name="Second restaurant"))
            for role in ("waiter", "kitchen"):
                conn.execute(
                    db.users.insert().values(
                        id=uuid4(),
                        restaurant_id=other,
                        identifier=f"other-{role}",
                        name=role,
                        role=role,
                        credential_hash=hash_secret("1234"),
                    )
                )
            conn.execute(
                db.restaurant_tables.insert().values(
                    id=table, restaurant_id=other, label="Second", capacity=4
                )
            )
            conn.execute(
                db.menu_items.insert().values(
                    id=item,
                    restaurant_id=other,
                    names={"en": "Tea", "hi": "चाय", "te": "టీ"},
                    aliases=["tea"],
                    category="Drinks",
                    price_paise=3000,
                )
            )

        def login_other(role):
            return checked(
                client.post(
                    f"{API}/auth/login", json={"identifier": f"other-{role}", "pin": "1234"}
                ),
                "AuthSession",
            )

        second_waiter = bearer(login_other("waiter"))
        second_kitchen = login_other("kitchen")
        for suffix in ("/sessions/" + first["id"],):
            checked(client.get(API + suffix, headers=second_waiter), "ApiError", 404)
        checked(
            client.post(
                f"{API}/sessions/{first['id']}/drafts",
                headers=second_waiter,
                json={"source": "typed", "text": "one tea"},
            ),
            "ApiError",
            404,
        )
        checked(
            client.post(
                f"{API}/sessions/{first['id']}/drafts",
                headers=waiter,
                json={"source": "manual", "items": [{"menu_item_id": str(item), "quantity": 1}]},
            ),
            "ApiError",
            422,
        )

        def place(session, headers, menu_id):
            draft = checked(
                client.post(
                    f"{API}/sessions/{session['id']}/drafts",
                    headers=headers,
                    json={
                        "source": "manual",
                        "items": [
                            {"menu_item_id": menu_id, "quantity": 1, "instructions": "no sugar"}
                        ],
                    },
                ),
                "Draft",
                201,
            )
            receipt = checked(
                client.post(
                    f"{API}/drafts/{draft['id']}/confirm",
                    headers={**headers, "Idempotency-Key": "place"},
                    json={"revision": 1, "acknowledge_preparing_change": False},
                ),
                "ConfirmedTickets",
            )
            return receipt["tickets"][0]["id"]

        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "authenticate", "access_token": second_kitchen["access_token"]})
            first_ticket = place(
                first,
                waiter,
                client.get(f"{API}/menu/items", headers=waiter).json()["items"][0]["id"],
            )
            second = create_session(client, second_waiter)
            second_ticket = place(second, second_waiter, str(item))
            assert ws.receive_json()["order_id"] == second_ticket
        second_headers = bearer(second_kitchen)
        events = checked(
            client.get(f"{API}/events?after_seq=0", headers=second_headers), "EventPage"
        )
        assert [e["order_id"] for e in events["events"]] == [second_ticket]
        visible = checked(
            client.get(f"{API}/kitchen/orders", headers=second_headers), "KitchenQueue"
        )
        assert [t["id"] for t in visible["tickets"]] == [second_ticket]
        assert first_ticket != second_ticket
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "authenticate", "access_token": "invalid"})
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
            assert exc.value.code == 1008
