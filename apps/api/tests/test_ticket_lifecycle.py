from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import select
from test_demo_access import API, bearer, checked, demo, start
from test_first_ticket import create_session

from app.service.order_tables import outbox

FIRST = "two chicken lollipops and one chicken biryani"
CHANGE = "change the chicken biryani to paneer biryani"
LANGUAGES = [CHANGE, "चिकन बिरयानी की जगह पनीर बिरयानी कर दो", "చికెన్ బిర్యానీ బదులు పనీర్ బిర్యానీ ఇవ్వండి"]


def propose(client, waiter, s, text):
    return checked(
        client.post(
            f"{API}/sessions/{s['id']}/drafts",
            headers=waiter,
            json={"source": "typed", "text": text},
        ),
        "Draft",
        201,
    )


def send(client, waiter, draft, *, allow=False, key=None):
    return client.post(
        f"{API}/drafts/{draft['id']}/confirm",
        headers={**waiter, "Idempotency-Key": key or str(uuid4())},
        json={"revision": draft["revision"], "acknowledge_preparing_change": allow},
    )


def queue(client, kitchen):
    return checked(client.get(f"{API}/kitchen/orders", headers=kitchen), "KitchenQueue")


def stage(client, kitchen, ticket, status):
    return checked(
        client.patch(
            f"{API}/orders/{ticket['id']}/status",
            headers=kitchen,
            json={"version": ticket["version"], "status": status},
        ),
        "Ticket",
    )


def setup_case(client, text=FIRST):
    waiter = bearer(demo(client, "waiter"))
    kitchen = bearer(demo(client, "kitchen"))
    s = create_session(client, waiter)
    checked(send(client, waiter, propose(client, waiter, s, text)), "ConfirmedTickets")
    return waiter, kitchen, s, queue(client, kitchen)["tickets"][0]


@pytest.mark.parametrize("text", LANGUAGES)
def test_review_preparing_replacement_and_ack(database, text):
    with start(database) as client:
        waiter, kitchen, s, t = setup_case(client)
        t = stage(client, kitchen, t, "preparing")
        draft = propose(client, waiter, s, text)
        assert (
            not draft["issues"]
            and len(draft["operations"]) == 1
            and draft["operations"][0]["type"] == "replace_item"
        )
        assert draft["expected_tickets"] == [{"id": t["id"], "version": t["version"]}]
        warning = checked(send(client, waiter, draft), "ConflictError", 409)
        assert warning["code"] == "preparing_acknowledgment_required"
        checked(send(client, waiter, draft, allow=True), "ConfirmedTickets")
        changed = queue(client, kitchen)["tickets"][0]
        assert [(v["name"], v["quantity"]) for v in changed["items"]] == [
            ("Chicken Lollipop", 2),
            ("Paneer Biryani", 1),
        ]
        [diff] = changed["unacknowledged_changes"]
        [item] = diff["items"]
        assert (
            item["kind"] == "item_replaced"
            and item["before"]["name"] == "Chicken Biryani"
            and item["after"]["name"] == "Paneer Biryani"
        )
        url = f"{API}/orders/{t['id']}/events/{diff['event_id']}/ack"
        assert client.post(url, headers=waiter).status_code == 403
        cleared = checked(client.post(url, headers=kitchen), "Ticket")
        assert (
            not cleared["unacknowledged_changes"]
            and client.post(url, headers=kitchen).json() == cleared
        )
        ev = checked(client.get(f"{API}/events?after_seq=0", headers=kitchen), "EventPage")[
            "events"
        ]
        assert [e["type"] for e in ev].count("order.modified") == 1
        assert [e["type"] for e in ev].count("order.change_acknowledged") == 1
        with database.connect() as conn:
            archived = conn.scalar(select(outbox.c.changes).where(outbox.c.id == diff["event_id"]))
            assert archived == [item]


def test_contextual_changes_are_reviewable_and_keep_each_diff(database):
    with start(database) as client:
        waiter, kitchen, session, ticket = setup_case(
            client, "one coffee and one chicken lollipop and one Chicken Biryani"
        )
        actions = [
            ("change that to paneer biryani", "replace_item", "Paneer Biryani", 1, ""),
            ("add one more coffee", "change_quantity", "Filter Coffee", 2, ""),
            ("change coffee quantity to three", "change_quantity", "Filter Coffee", 3, ""),
            ("coffee की मात्रा दो कर दो", "change_quantity", "Filter Coffee", 2, ""),
            ("coffee పరిమాణం మూడు", "change_quantity", "Filter Coffee", 3, ""),
            (
                "change coffee instructions to no sugar",
                "set_instructions",
                "Filter Coffee",
                3,
                "no sugar",
            ),
            ("coffee के लिए निर्देश कम चीनी", "set_instructions", "Filter Coffee", 3, "कम चीनी"),
            ("coffee సూచనలు తక్కువ చక్కెర", "set_instructions", "Filter Coffee", 3, "తక్కువ చక్కెర"),
        ]
        for phrase, kind, name, count, note in actions:
            draft = propose(client, waiter, session, phrase)
            assert not draft["issues"], phrase
            assert [op["type"] for op in draft["operations"]] == [kind]
            checked(send(client, waiter, draft), "ConfirmedTickets")
            [updated] = queue(client, kitchen)["tickets"]
            assert updated["id"] == ticket["id"]
            [line] = [i for i in updated["items"] if i["name"] == name]
            assert (line["quantity"], line["instructions"]) == (count, note)
        removal = propose(client, waiter, session, "remove the starter")
        assert [o["type"] for o in removal["operations"]] == ["remove_item"]
        checked(send(client, waiter, removal), "ConfirmedTickets")
        [updated] = queue(client, kitchen)["tickets"]
        assert {i["name"] for i in updated["items"]} == {"Filter Coffee", "Paneer Biryani"}
        assert len(updated["unacknowledged_changes"]) == len(actions) + 1


@pytest.mark.parametrize("terminal", ["ready", "served"])
def test_terminal_replacement_close_reuse_and_rebase(database, terminal):
    with start(database) as client:
        waiter, kitchen, s, t = setup_case(client)
        d = propose(client, waiter, s, CHANGE)
        t = stage(client, kitchen, t, "preparing")
        stale = checked(send(client, waiter, d), "ConflictError", 409)
        assert stale["code"] == "stale_ticket" and stale["current"]["version"] == t["version"]
        t = stage(client, kitchen, t, "ready")
        if terminal == "served":
            t = stage(client, kitchen, t, "served")
        recovered = checked(
            client.patch(
                f"{API}/drafts/{d['id']}",
                headers=waiter,
                json={"revision": d["revision"], "text": CHANGE},
            ),
            "Draft",
        )
        new = checked(send(client, waiter, recovered), "ConfirmedTickets")["tickets"][0]
        assert new["id"] != t["id"]
        old, new_ticket = queue(client, kitchen)["tickets"]
        assert old == t and new_ticket["items"][0]["name"] == "Paneer Biryani"
        close = f"{API}/sessions/{s['id']}/end"
        blocked = checked(client.post(close, headers=waiter), "ConflictError", 409)
        assert blocked["code"] == "active_kitchen_tickets"
        if terminal == "ready":
            stage(client, kitchen, old, "served")
        for name in ("preparing", "ready", "served"):
            new_ticket = stage(client, kitchen, new_ticket, name)
        open_d = propose(client, waiter, s, "one coffee")
        assert checked(client.post(close, headers=waiter), "TableSession")["status"] == "ended"
        assert (
            client.get(f"{API}/drafts/{open_d['id']}", headers=waiter).json()["status"]
            == "discarded"
        )
        new_s = create_session(client, waiter)
        assert new_s["id"] != s["id"] and not new_s["tickets"]
        assert propose(client, waiter, new_s, CHANGE)["issues"]


def test_concurrent_replay_and_ambiguous_references(database):
    with start(database) as client:
        waiter, kitchen, s, _t = setup_case(client)
        second = propose(client, waiter, s, "one chicken lollipop")
        checked(send(client, waiter, second), "ConfirmedTickets")
        ambiguous = propose(client, waiter, s, "remove the starter")
        assert ambiguous["issues"] and not ambiguous["operations"]
        snapshot = queue(client, kitchen)
        with ThreadPoolExecutor(2) as pool:
            list(
                pool.map(
                    lambda ticket: stage(client, kitchen, ticket, "preparing"), snapshot["tickets"]
                )
            )
        events = checked(
            client.get(f"{API}/events?after_seq={snapshot['last_seq']}", headers=kitchen),
            "EventPage",
        )
        assert {e["order_id"] for e in events["events"]} == {t["id"] for t in snapshot["tickets"]}
        assert events["next_seq"] == queue(client, kitchen)["last_seq"]
