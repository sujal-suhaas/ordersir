from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Header, Request
from pydantic import Field
from sqlalchemy import insert, select, update

from app.db import restaurant_tables
from app.errors import ApiError
from app.service import orders as service
from app.service.catalog import Identity, require_role
from app.service.draft_contract import ContractModel, DraftInput, DraftOperation, Quantity
from app.service.order_tables import drafts, orders, outbox, sessions

router = APIRouter(prefix="/api/v1")
Positive = Annotated[int, Field(gt=0, strict=True)]
Text = Annotated[str, Field(min_length=1)]


class OpenSession(ContractModel):
    guest_count: int = Field(gt=0, le=2_147_483_647, strict=True)


class TextBody(ContractModel):
    source: Literal["typed", "sample"]
    text: Text


class MenuLine(ContractModel):
    menu_item_id: UUID
    quantity: Quantity
    instructions: str = ""


class ManualBody(ContractModel):
    source: Literal["manual"]
    items: list[MenuLine] = Field(min_length=1)


class EditText(ContractModel):
    revision: Positive
    text: Text


class EditOperations(ContractModel):
    revision: Positive
    operations: list[DraftOperation]
    resolved_issue_ids: list[UUID]


class Confirm(ContractModel):
    revision: Positive
    acknowledge_preparing_change: bool


@router.post("/tables/{table_id}/sessions", status_code=201)
def start_session(
    table_id: UUID, body: OpenSession, request: Request, user: Identity, background: BackgroundTasks
):
    require_role(user, {"waiter"})
    with request.app.state.engine.begin() as conn:
        service.lock_restaurant(conn, user.restaurant_id)
        table = conn.scalar(
            select(restaurant_tables.c.id).where(
                restaurant_tables.c.id == table_id,
                restaurant_tables.c.restaurant_id == user.restaurant_id,
            )
        )
        if table is None:
            raise service.missing()
        active = conn.scalar(
            select(sessions.c.id).where(
                sessions.c.restaurant_id == user.restaurant_id,
                sessions.c.table_id == table_id,
                sessions.c.status == "active",
            )
        )
        if active:
            session = service.session_row(conn, user, active)
            raise ApiError(
                409,
                "table_in_use",
                "This table already has an active session.",
                service.session_view(conn, user, session),
            )
        sid = uuid4()
        conn.execute(
            insert(sessions).values(
                id=sid,
                restaurant_id=user.restaurant_id,
                table_id=table_id,
                waiter_id=user.id,
                guest_count=body.guest_count,
                status="active",
                started_at=service.now(),
            )
        )
        service.event(
            conn, user.restaurant_id, "session.started", table_id=table_id, session_id=sid
        )
        result = service.session_view(conn, user, service.session_row(conn, user, sid))
    background.add_task(request.app.state.outbox_wakeup.publish)
    return result


@router.get("/sessions/{session_id}")
def get_session(session_id: UUID, request: Request, user: Identity):
    require_role(user, {"waiter", "owner", "manager"})
    with request.app.state.engine.connect() as conn:
        return service.session_view(conn, user, service.session_row(conn, user, session_id))


@router.post("/sessions/{session_id}/drafts", status_code=201)
async def create_draft(
    session_id: UUID, body: TextBody | ManualBody, request: Request, user: Identity
):
    require_role(user, {"waiter"})
    if isinstance(body, TextBody):
        inp = DraftInput(session_id=session_id, text=body.text, source=body.source)
        did = await request.app.state.drafts.create_from_transcript(user, inp)
    else:
        ops = [{"type": "add_item", **line.model_dump(mode="json")} for line in body.items]
        with request.app.state.engine.begin() as conn:
            service.lock_restaurant(conn, user.restaurant_id)
            session = service.session_row(conn, user, session_id, write=True)
            service.available_items(conn, user, ops)
            did = service.persist_draft(conn, user, session, "manual", "", ops, [])
    await request.app.state.outbox_wakeup.publish()
    return get_draft(did, request, user)


@router.get("/drafts/{id}")
def get_draft(id: UUID, request: Request, user: Identity):
    require_role(user, {"waiter"})
    with request.app.state.engine.connect() as conn:
        return service.draft_view(service.draft_row(conn, user, id))


@router.patch("/drafts/{id}")
async def edit_draft(id: UUID, body: EditText | EditOperations, request: Request, user: Identity):
    require_role(user, {"waiter"})
    if isinstance(body, EditText):
        with request.app.state.engine.connect() as conn:
            row = service.draft_row(conn, user, id)
            service.check_pending(row, body.revision)
        parsed = await request.app.state.drafts.extract(user, row.session_id, body.text)
    with request.app.state.engine.begin() as conn:
        service.lock_restaurant(conn, user.restaurant_id)
        row = service.draft_row(conn, user, id)
        service.check_pending(row, body.revision)
        service.session_row(conn, user, row.session_id, write=True)
        if isinstance(body, EditText):
            values = {
                "text": body.text,
                "issues": parsed["issues"],
                "operations": parsed["operations"],
                "expected_tickets": parsed["expected_tickets"],
            }
        else:
            resolved = {str(issue) for issue in body.resolved_issue_ids}
            if not resolved.issubset({issue["id"] for issue in row.issues}):
                raise ApiError(
                    422, "unknown_issue", "Reload the draft to review its current issues."
                )
            values = {
                "operations": [op.model_dump(mode="json") for op in body.operations],
                "issues": [issue for issue in row.issues if issue["id"] not in resolved],
            }
            expected = service.versions_for(
                values["operations"],
                service.ticket_rows(conn, user.restaurant_id, sid=row.session_id),
            )
            prior_versions = {t["id"]: t["version"] for t in row.expected_tickets}
            values["expected_tickets"] = [
                {**t, "version": prior_versions.get(t["id"], t["version"])} for t in expected
            ]
        service.available_items(conn, user, values["operations"])
        conn.execute(
            update(drafts)
            .where(drafts.c.id == id, drafts.c.restaurant_id == user.restaurant_id)
            .values(**values, revision=row.revision + 1)
        )
        return service.draft_view(service.draft_row(conn, user, id))


@router.post("/drafts/{id}/confirm")
def confirm_draft(
    id: UUID,
    body: Confirm,
    request: Request,
    user: Identity,
    background: BackgroundTasks,
    idempotency_key: Annotated[str, Header(min_length=1, max_length=128)],
):
    require_role(user, {"waiter"})
    with request.app.state.engine.begin() as conn:
        result = service.confirm(conn, user, id, idempotency_key, body.model_dump())
    background.add_task(request.app.state.outbox_wakeup.publish)
    return result


class Stage(ContractModel):
    version: Positive
    status: Literal["preparing", "ready", "served"]


def current_ticket(conn, user, oid):
    ticket = service.ticket_rows(conn, user.restaurant_id, oid=oid)
    if not ticket:
        raise service.missing()
    return ticket[0]


@router.patch("/orders/{id}/status")
def advance(id: UUID, body: Stage, request: Request, user: Identity, background: BackgroundTasks):
    require_role(user, {"kitchen"})
    with request.app.state.engine.begin() as conn:
        service.lock_restaurant(conn, user.restaurant_id)
        ticket = current_ticket(conn, user, id)
        if body.version != ticket["version"]:
            raise ApiError(409, "stale_ticket", "Review the current ticket status.", ticket)
        next_stage = {"new": "preparing", "preparing": "ready", "ready": "served"}.get(
            ticket["status"]
        )
        if body.status != next_stage:
            raise ApiError(409, "invalid_transition", "Choose the next kitchen stage.", ticket)
        version = body.version + 1
        conn.execute(
            update(orders)
            .where(orders.c.id == id, orders.c.restaurant_id == user.restaurant_id)
            .values(status=body.status, version=version)
        )
        service.event(
            conn,
            user.restaurant_id,
            "order.status_changed",
            order_id=id,
            session_id=ticket["session_id"],
            table_id=ticket["table_id"],
            version=version,
        )
        result = current_ticket(conn, user, id)
    background.add_task(request.app.state.outbox_wakeup.publish)
    return result


@router.post("/orders/{id}/events/{event_id}/ack")
def acknowledge(
    id: UUID, event_id: UUID, request: Request, user: Identity, background: BackgroundTasks
):
    require_role(user, {"kitchen"})
    with request.app.state.engine.begin() as conn:
        service.lock_restaurant(conn, user.restaurant_id)
        ticket = current_ticket(conn, user, id)
        if not conn.scalar(
            select(outbox.c.id).where(
                outbox.c.id == event_id,
                outbox.c.restaurant_id == user.restaurant_id,
                outbox.c.order_id == id,
                outbox.c.type.in_(["order.modified", "order.cancelled"]),
            )
        ):
            raise service.missing()
        changes = [c for c in ticket["unacknowledged_changes"] if c["event_id"] != str(event_id)]
        if len(changes) == len(ticket["unacknowledged_changes"]):
            return ticket
        conn.execute(
            update(orders)
            .where(orders.c.id == id, orders.c.restaurant_id == user.restaurant_id)
            .values(unacknowledged_changes=changes)
        )
        service.event(
            conn,
            user.restaurant_id,
            "order.change_acknowledged",
            order_id=id,
            session_id=ticket["session_id"],
            table_id=ticket["table_id"],
            version=ticket["version"],
        )
        result = current_ticket(conn, user, id)
    background.add_task(request.app.state.outbox_wakeup.publish)
    return result


@router.post("/sessions/{id}/end")
def end_session(id: UUID, request: Request, user: Identity, background: BackgroundTasks):
    require_role(user, {"waiter"})
    with request.app.state.engine.begin() as conn:
        service.lock_restaurant(conn, user.restaurant_id)
        session = service.session_row(conn, user, id)
        current = service.session_view(conn, user, session)
        if session.status == "ended":
            return current
        if any(t["status"] in {"new", "preparing", "ready"} for t in current["tickets"]):
            raise ApiError(
                409,
                "active_kitchen_tickets",
                "Complete the active tickets before closing this table.",
                current,
            )
        conn.execute(
            update(sessions)
            .where(sessions.c.id == id, sessions.c.restaurant_id == user.restaurant_id)
            .values(status="ended", ended_at=service.now())
        )
        conn.execute(
            update(drafts)
            .where(
                drafts.c.session_id == id,
                drafts.c.restaurant_id == user.restaurant_id,
                drafts.c.status == "pending_review",
            )
            .values(status="discarded", revision=drafts.c.revision + 1)
        )
        service.event(
            conn, user.restaurant_id, "session.ended", session_id=id, table_id=session.table_id
        )
        result = service.session_view(conn, user, service.session_row(conn, user, id))
    background.add_task(request.app.state.outbox_wakeup.publish)
    return result
