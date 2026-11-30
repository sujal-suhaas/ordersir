import os

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Table,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import make_url


def database_url(override: str | None = None):
    url = make_url(override or os.environ["DATABASE_URL"])
    if url.drivername in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg")
    return url


metadata = MetaData()
restaurants = Table(
    "restaurants",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("name", Text, nullable=False),
)
settings = Table(
    "app_settings",
    metadata,
    Column("key", Text, primary_key=True),
    Column("value", Text, nullable=False),
)
users = Table(
    "users",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("restaurant_id", Uuid, ForeignKey("restaurants.id"), nullable=False),
    Column("identifier", Text, nullable=False, unique=True),
    Column("name", Text, nullable=False),
    Column("role", Text, nullable=False),
    Column("credential_hash", Text, nullable=False),
    Column("is_demo", Boolean, server_default=text("false"), nullable=False),
    Column("is_active", Boolean, server_default=text("true"), nullable=False),
    Column("failed_attempts", Integer, server_default=text("0"), nullable=False),
    Column("locked_until", DateTime(timezone=True)),
    CheckConstraint("role IN ('owner','manager','waiter','kitchen')"),
    Index("users_restaurant_idx", "restaurant_id"),
)
auth_sessions = Table(
    "auth_sessions",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("user_id", Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("refresh_hash", Text, nullable=False, unique=True),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Index("auth_sessions_user_idx", "user_id"),
)
menu_items = Table(
    "menu_items",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("restaurant_id", Uuid, ForeignKey("restaurants.id"), nullable=False),
    Column("names", JSONB, nullable=False),
    Column("aliases", JSONB, nullable=False),
    Column("category", Text, nullable=False),
    Column("price_paise", Integer, nullable=False),
    Column("available", Boolean, nullable=False, server_default=text("true")),
    CheckConstraint("price_paise >= 0"),
    Index("menu_items_restaurant_idx", "restaurant_id"),
)
restaurant_tables = Table(
    "restaurant_tables",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("restaurant_id", Uuid, ForeignKey("restaurants.id"), nullable=False),
    Column("label", Text, nullable=False),
    Column("capacity", Integer, nullable=False),
    CheckConstraint("capacity > 0"),
    UniqueConstraint("restaurant_id", "label"),
)
