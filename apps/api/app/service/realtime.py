"""Serve committed events to authorized HTTP and WebSocket subscribers."""

import asyncio
from contextlib import suppress

from fastapi import APIRouter, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select

from app.errors import ApiError
from app.identity.auth import principal_from_token
from app.service.catalog import Identity, require_role
from app.service.draft_contract import TicketState
from app.service.order_tables import outbox, sessions
from app.service.orders import ticket_rows, utc

router = APIRouter()


def visible(user):
    condition = outbox.c.restaurant_id == user.restaurant_id
    if user.role == "kitchen":
        return condition & outbox.c.order_id.is_not(None)
    if user.role == "waiter":
        return condition & outbox.c.session_id.in_(
            select(sessions.c.id).where(
                sessions.c.restaurant_id == user.restaurant_id, sessions.c.waiter_id == user.id
            )
        )
    return condition


def event_cursor(conn, user):
    return conn.scalar(select(func.coalesce(func.max(outbox.c.seq), 0)).where(visible(user)))


def page(conn, user, after_seq):
    rows = (
        conn.execute(
            select(outbox)
            .where(visible(user), outbox.c.seq > after_seq)
            .order_by(outbox.c.seq)
            .limit(101)
        )
        .mappings()
        .all()
    )
    events = [
        {
            **{k: v for k, v in r.items() if v is not None and k != "changes"},
            "occurred_at": utc(r.occurred_at),
        }
        for r in rows[:100]
    ]
    return {
        "events": events,
        "has_more": len(rows) > 100,
        "next_seq": events[-1]["seq"] if events else after_seq,
    }


@router.get("/api/v1/kitchen/orders")
def kitchen_queue(user: Identity, request: Request, status: TicketState | None = None):
    require_role(user, {"kitchen", "owner", "manager"})
    with request.app.state.engine.connect().execution_options(
        isolation_level="REPEATABLE READ"
    ) as conn:
        return {
            "tickets": ticket_rows(conn, user.restaurant_id, status=status),
            "last_seq": event_cursor(conn, user),
        }


@router.get("/api/v1/events")
def replay(user: Identity, request: Request, after_seq: int = Query(ge=0)):
    with request.app.state.engine.connect() as conn:
        return page(conn, user, after_seq)


class OutboxWakeup:
    """Wake subscribers after local commits. Periodic reads also recover missed wakeups."""

    def __init__(self):
        self.pending = asyncio.Event()

    async def publish(self):
        pending, self.pending = self.pending, asyncio.Event()
        pending.set()


def socket_read(ws, token, cursor):
    # Recheck token expiration, revocation and role on delivery as well as at connection time.
    user = principal_from_token(ws, token)
    with ws.app.state.engine.connect() as conn:
        return page(conn, user, cursor)


def handshake_cursors(engine):
    # Writers serialize before allocating their sequence within a restaurant.
    # A connection opened during a commit can therefore resume from its tenant's cursor.
    with engine.connect() as conn:
        return dict(
            conn.execute(
                select(outbox.c.restaurant_id, func.max(outbox.c.seq)).group_by(
                    outbox.c.restaurant_id
                )
            ).all()
        )


@router.websocket("/ws")
async def socket(ws: WebSocket):
    origin = ws.headers.get("origin")
    expected_scheme = "https" if ws.app.state.production or ws.url.scheme == "wss" else "http"
    if origin and origin.lower() != f"{expected_scheme}://{ws.url.netloc}".lower():
        await ws.close(code=1008)
        return
    cursors = await run_in_threadpool(handshake_cursors, ws.app.state.engine)
    await ws.accept()
    reader = None
    try:
        frame = await asyncio.wait_for(ws.receive_json(), timeout=5)
        if (
            not isinstance(frame, dict)
            or set(frame) != {"type", "access_token"}
            or frame["type"] != "authenticate"
            or not isinstance(frame["access_token"], str)
        ):
            raise ValueError("Invalid authentication frame")
        token = frame["access_token"]
        user = await run_in_threadpool(principal_from_token, ws, token)
        cursor = cursors.get(user.restaurant_id, 0)
        reader = asyncio.create_task(ws.receive())
        while not reader.done():
            pending = ws.app.state.outbox_wakeup.pending
            batch = await run_in_threadpool(socket_read, ws, token, cursor)
            for event in batch["events"]:
                await ws.send_json(jsonable_encoder(event))
            cursor = batch["next_seq"]
            if not batch["has_more"]:
                wakeup = asyncio.create_task(pending.wait())
                try:
                    await asyncio.wait(
                        {reader, wakeup}, timeout=1, return_when=asyncio.FIRST_COMPLETED
                    )
                finally:
                    wakeup.cancel()
                    with suppress(asyncio.CancelledError):
                        await wakeup
        if reader.result()["type"] != "websocket.disconnect":
            await ws.close(code=1008)
    except (ApiError, TimeoutError, ValueError):
        await ws.close(code=1008)
    except WebSocketDisconnect:
        pass
    finally:
        if reader and not reader.done():
            reader.cancel()
            with suppress(asyncio.CancelledError):
                await reader
