from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import and_, select

from app.db import menu_items, restaurant_tables
from app.errors import ApiError
from app.identity.auth import Principal, current_principal
from app.service.order_tables import sessions

router = APIRouter(prefix="/api/v1")
Identity = Annotated[Principal, Depends(current_principal)]


def require_role(principal: Principal, roles: set[str]):
    if principal.role not in roles:
        raise ApiError(403, "forbidden", "Your role cannot access this view.")


@router.get("/menu/items")
def menu(principal: Identity, request: Request):
    require_role(principal, {"waiter", "owner", "manager"})
    query = (
        select(menu_items)
        .where(menu_items.c.restaurant_id == principal.restaurant_id)
        .order_by(menu_items.c.id)
    )
    with request.app.state.engine.connect() as conn:
        rows = conn.execute(query).mappings()
        return {
            "items": [
                {
                    "id": row.id,
                    "name": row.names["en"],
                    "names": row.names,
                    "aliases": row.aliases,
                    "category": row.category,
                    "price_paise": row.price_paise,
                    "available": row.available,
                }
                for row in rows
            ]
        }


@router.get("/tables")
def tables(principal: Identity, request: Request):
    require_role(principal, {"waiter", "owner", "manager"})
    query = (
        select(restaurant_tables, sessions.c.id.label("active_session_id"))
        .outerjoin(
            sessions,
            and_(
                sessions.c.table_id == restaurant_tables.c.id,
                sessions.c.restaurant_id == principal.restaurant_id,
                sessions.c.status == "active",
            ),
        )
        .where(restaurant_tables.c.restaurant_id == principal.restaurant_id)
        .order_by(restaurant_tables.c.label)
    )
    with request.app.state.engine.connect() as conn:
        return {
            "tables": [
                {
                    "id": row.id,
                    "label": row.label,
                    "capacity": row.capacity,
                    "active_session_id": row.active_session_id,
                }
                for row in conn.execute(query)
            ]
        }
