"""Apply a reviewed draft to its captured ticket versions under the restaurant write lock."""

from uuid import uuid4

from sqlalchemy import func, insert, select, update

from app.errors import ApiError
from app.service import orders as service
from app.service.order_tables import orders


def item_snapshot(op, menu):
    item = menu[op["menu_item_id"]]
    return {
        "id": str(uuid4()),
        "menu_item_id": str(item.id),
        "name": item.names["en"],
        "price_paise": item.price_paise,
        "quantity": op["quantity"],
        "instructions": op["instructions"],
    }


def create_ticket(conn, user, session, source, items):
    oid = uuid4()
    stamp = service.now()
    local_day = func.date(func.timezone("Asia/Kolkata", orders.c.confirmed_at))
    number = 1 + conn.scalar(
        select(func.count())
        .select_from(orders)
        .where(
            orders.c.restaurant_id == user.restaurant_id,
            local_day == func.date(func.timezone("Asia/Kolkata", stamp)),
        )
    )
    conn.execute(
        insert(orders).values(
            id=oid,
            restaurant_id=user.restaurant_id,
            session_id=session.id,
            display_number=f"A-{number:03d}",
            confirmed_at=stamp,
            source=source,
            status="new",
            version=1,
            items=items,
            unacknowledged_changes=[],
        )
    )
    service.event(
        conn,
        user.restaurant_id,
        "order.created",
        order_id=oid,
        version=1,
        session_id=session.id,
        table_id=session.table_id,
    )
    return {"id": str(oid), "version": 1}


def apply(conn, user, session, draft, allow_preparing):
    menu = service.available_items(conn, user, draft.operations)
    current = service.ticket_rows(conn, user.restaurant_id, sid=session.id)
    by_id = {str(t["id"]): t for t in current}
    targets = {line["id"]: t for t in current for line in t["items"]}
    expected = {t["id"]: t["version"] for t in draft.expected_tickets}
    for tid, version in expected.items():
        t = by_id.get(tid)
        if not t or t["version"] != version:
            raise ApiError(
                409,
                "stale_ticket",
                "Review this change against the latest ticket.",
                t or service.draft_view(draft),
            )
    new_items = []
    changed = {}
    for op in draft.operations:
        kind = op["type"]
        if kind == "add_item":
            new_items.append(item_snapshot(op, menu))
            continue
        lid = op["target_order_item_id"]
        t = targets.get(lid)
        if not t or str(t["id"]) not in expected:
            raise ApiError(422, "unknown_line", "Choose an item from the current session.")
        if t["status"] in {"ready", "served"}:
            if kind != "replace_item":
                raise ApiError(409, "terminal_ticket", "Use a new order for a finished ticket.", t)
            new_items.append(item_snapshot(op, menu))
            continue
        if t["status"] == "preparing" and not allow_preparing:
            raise ApiError(
                409,
                "preparing_acknowledgment_required",
                "The kitchen is preparing this ticket. Confirm you want to change it.",
                t,
            )
        before = next((i for i in t["items"] if i["id"] == lid), None)
        if not before:
            raise ApiError(
                422, "unknown_line", "This item was removed by another operation in the draft."
            )
        idx = t["items"].index(before)
        if kind == "replace_item":
            after = item_snapshot(op, menu)
            event_kind = "item_replaced"
        elif kind == "remove_item":
            after = None
            event_kind = "item_removed"
        elif kind == "change_quantity":
            after = {**before, "quantity": op["quantity"]}
            event_kind = "quantity_changed"
        else:
            after = {**before, "instructions": op["instructions"]}
            event_kind = "instructions_changed"
        if after is None:
            t["items"].pop(idx)
        else:
            t["items"][idx] = after
        changed.setdefault(str(t["id"]), []).append(
            {"kind": event_kind, "before": before, "after": after}
        )
    results = []
    for tid, diffs in changed.items():
        t = by_id[tid]
        event_id = uuid4()
        version = t["version"] + 1
        changes = [
            *t["unacknowledged_changes"],
            {
                "event_id": str(event_id),
                "occurred_at": service.utc(service.now()),
                "requires_acknowledgment": True,
                "items": diffs,
            },
        ]
        status = t["status"] if t["items"] else "cancelled"
        conn.execute(
            update(orders)
            .where(orders.c.id == t["id"], orders.c.restaurant_id == user.restaurant_id)
            .values(
                items=t["items"], version=version, status=status, unacknowledged_changes=changes
            )
        )
        service.event(
            conn,
            user.restaurant_id,
            "order.modified" if t["items"] else "order.cancelled",
            event_id=event_id,
            session_id=session.id,
            table_id=session.table_id,
            order_id=t["id"],
            version=version,
            changes=diffs,
        )
        results.append({"id": tid, "version": version})
    if new_items:
        results.append(create_ticket(conn, user, session, draft.source, new_items))
    return {"draft_id": str(draft.id), "tickets": results}
