"""Restaurant order transactions. Rows, outbox notifications and receipts commit together."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import insert, select, update

from app.db import menu_items, restaurant_tables, restaurants
from app.errors import ApiError
from app.service.draft_contract import DraftInput, MenuCandidate, SessionLine
from app.service.order_tables import drafts, orders, outbox, receipts, sessions


def now():
    return datetime.now(UTC)


def utc(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z") if value else None


def missing():
    return ApiError(404, "not_found", "This resource is unavailable.")


def lock_restaurant(conn, tenant):
    # Serialize the short write section per tenant before allocating outbox sequences.
    # A later writer cannot publish a higher cursor ahead of an uncommitted older event.
    conn.execute(select(restaurants.c.id).where(restaurants.c.id == tenant).with_for_update()).one()


def event(conn, tenant, kind, *, event_id=None, **links):
    return conn.scalar(
        insert(outbox)
        .values(id=event_id or uuid4(), restaurant_id=tenant, type=kind, occurred_at=now(), **links)
        .returning(outbox.c.seq)
    )


def session_row(conn, user, sid, *, write=False):
    where = [sessions.c.restaurant_id == user.restaurant_id, sessions.c.id == sid]
    if user.role == "waiter":
        where.append(sessions.c.waiter_id == user.id)
    row = (
        conn.execute(
            select(sessions, restaurant_tables.c.label.label("table_label"))
            .join(restaurant_tables, restaurant_tables.c.id == sessions.c.table_id)
            .where(*where, restaurant_tables.c.restaurant_id == user.restaurant_id)
        )
        .mappings()
        .first()
    )
    if row is None:
        raise missing()
    if write and row.status != "active":
        raise ApiError(
            409, "session_ended", "This session has ended.", session_view(conn, user, row)
        )
    return row


def ticket_rows(conn, tenant, *, sid=None, status=None, oid=None):
    query = (
        select(orders, sessions.c.table_id, restaurant_tables.c.label.label("table_label"))
        .join(sessions, orders.c.session_id == sessions.c.id)
        .join(restaurant_tables, sessions.c.table_id == restaurant_tables.c.id)
        .where(
            orders.c.restaurant_id == tenant,
            sessions.c.restaurant_id == tenant,
            restaurant_tables.c.restaurant_id == tenant,
        )
    )
    if sid is not None:
        query = query.where(orders.c.session_id == sid)
    if oid is not None:
        query = query.where(orders.c.id == oid)
    if status:
        query = query.where(orders.c.status == status)
    result = []
    for row in conn.execute(query.order_by(orders.c.confirmed_at, orders.c.id)).mappings():
        fields = {k: v for k, v in row.items() if k != "restaurant_id"}
        fields["confirmed_at"] = utc(row.confirmed_at)
        result.append(fields)
    return result


def session_view(conn, user, row):
    return {
        "id": row.id,
        "table_id": row.table_id,
        "table_label": row.table_label,
        "guest_count": row.guest_count,
        "started_at": utc(row.started_at),
        "ended_at": utc(row.ended_at),
        "status": row.status,
        "tickets": ticket_rows(conn, user.restaurant_id, sid=row.id),
    }


def draft_row(conn, user, did):
    row = (
        conn.execute(
            select(drafts)
            .join(sessions, sessions.c.id == drafts.c.session_id)
            .where(
                drafts.c.id == did,
                drafts.c.restaurant_id == user.restaurant_id,
                sessions.c.restaurant_id == user.restaurant_id,
                sessions.c.waiter_id == user.id,
            )
        )
        .mappings()
        .first()
    )
    if row is None:
        raise missing()
    return row


def draft_view(row):
    return {
        k: v
        for k, v in row.items()
        if k not in {"restaurant_id", "created_at", "proposed_operations"}
    }


def check_pending(row, revision):
    if row.revision != revision or row.status != "pending_review":
        raise ApiError(
            409, "stale_draft", "Reload the current draft before continuing.", draft_view(row)
        )


def menu(conn, user):
    return (
        conn.execute(select(menu_items).where(menu_items.c.restaurant_id == user.restaurant_id))
        .mappings()
        .all()
    )


def available_items(conn, user, operations):
    ids = {str(o["menu_item_id"]) for o in operations if "menu_item_id" in o}
    items = {
        str(r.id): r
        for r in conn.execute(
            select(menu_items)
            .where(
                menu_items.c.restaurant_id == user.restaurant_id,
                menu_items.c.id.in_(ids),
                menu_items.c.available,
            )
            .with_for_update(read=True)
        ).mappings()
    }
    if ids != items.keys():
        raise ApiError(
            422, "invalid_menu_item", "Check the selected dish against the available menu."
        )
    return items


def versions_for(operations, tickets):
    line_map = {i["id"]: t for t in tickets for i in t["items"]}
    expected = {}
    for op in operations:
        if target := op.get("target_order_item_id"):
            ticket = line_map.get(str(target))
            if not ticket or ticket["status"] == "cancelled":
                raise ApiError(422, "unknown_line", "Choose a current item from this table.")
            expected[str(ticket["id"])] = ticket["version"]
    return [{"id": k, "version": v} for k, v in expected.items()]


def persist_draft(
    conn, user, session, source, text, operations, issues, recording_id=None, expected_tickets=()
):
    did = uuid4()
    conn.execute(
        insert(drafts).values(
            id=did,
            restaurant_id=user.restaurant_id,
            session_id=session.id,
            source=source,
            text=text,
            recording_id=recording_id,
            created_at=now(),
            revision=1,
            status="pending_review",
            proposed_operations=operations,
            operations=operations,
            issues=issues,
            expected_tickets=list(expected_tickets),
        )
    )
    event(
        conn,
        user.restaurant_id,
        "draft.ready",
        session_id=session.id,
        table_id=session.table_id,
        draft_id=did,
    )
    return did


class OrderDraftService:
    def __init__(self, engine, extractor):
        self.engine, self.extractor = engine, extractor

    async def extract(self, user, sid, text):
        with self.engine.connect() as conn:
            session_row(conn, user, sid, write=True)
            tickets = ticket_rows(conn, user.restaurant_id, sid=sid)
            lines = tuple(
                SessionLine(
                    target_order_item_id=i["id"],
                    menu_item_id=i["menu_item_id"],
                    name=i["name"],
                    order_id=t["id"],
                    order_version=t["version"],
                    status=t["status"],
                    quantity=i["quantity"],
                    instructions=i["instructions"],
                )
                for t in tickets
                if t["status"] != "cancelled"
                for i in t["items"]
            )
            turns = tuple(
                reversed(
                    conn.scalars(
                        select(drafts.c.text)
                        .where(
                            drafts.c.restaurant_id == user.restaurant_id,
                            drafts.c.session_id == sid,
                            drafts.c.status == "confirmed",
                        )
                        .order_by(drafts.c.created_at.desc())
                        .limit(5)
                    ).all()
                )
            )
            candidates = tuple(
                MenuCandidate.model_validate(
                    {
                        "id": r.id,
                        "names": r.names,
                        "aliases": r.aliases,
                        "category": r.category,
                        "available": r.available,
                    }
                )
                for r in menu(conn, user)
            )
        result = await self.extractor.extract(
            text, menu=candidates, lines=lines, recent_confirmed_turns=turns
        )
        proposal = result.model_dump(mode="json")
        proposal["expected_tickets"] = versions_for(proposal["operations"], tickets)
        return proposal

    async def create_from_transcript(self, principal, draft: DraftInput):
        proposed = await self.extract(principal, draft.session_id, draft.text)
        with self.engine.begin() as conn:
            lock_restaurant(conn, principal.restaurant_id)
            session = session_row(conn, principal, draft.session_id, write=True)
            available_items(conn, principal, proposed["operations"])
            return persist_draft(
                conn,
                principal,
                session,
                draft.source,
                draft.text,
                proposed["operations"],
                proposed["issues"],
                draft.recording_id,
                proposed["expected_tickets"],
            )


def confirm(conn, user, did, key, body):
    lock_restaurant(conn, user.restaurant_id)
    row = draft_row(conn, user, did)
    old = (
        conn.execute(
            select(receipts).where(
                receipts.c.restaurant_id == user.restaurant_id, receipts.c.key == key
            )
        )
        .mappings()
        .first()
    )
    if old:
        if old.user_id == user.id and old.draft_id == did and old.request == body:
            return old.result
        raise ApiError(
            409, "key_reused", "Use a new key for a different confirmation.", draft_view(row)
        )
    check_pending(row, body["revision"])
    session = session_row(conn, user, row.session_id, write=True)
    if row.issues or not row.operations:
        raise ApiError(
            422,
            "unresolved_draft",
            "Resolve all issues and add at least one item before confirming.",
        )
    from app.service.apply_order import apply

    result = apply(conn, user, session, row, body["acknowledge_preparing_change"])
    conn.execute(
        update(drafts)
        .where(drafts.c.id == did, drafts.c.restaurant_id == user.restaurant_id)
        .values(status="confirmed", revision=row.revision + 1)
    )
    conn.execute(
        insert(receipts).values(
            restaurant_id=user.restaurant_id,
            user_id=user.id,
            key=key,
            draft_id=did,
            request=body,
            result=result,
        )
    )
    return result
