from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Integer, Table, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB

from app.db import metadata

recordings = Table(
    "recordings",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("restaurant_id", Uuid, ForeignKey("restaurants.id"), nullable=False),
    Column("session_id", Uuid, ForeignKey("table_sessions.id"), nullable=False),
    Column("waiter_id", Uuid, ForeignKey("users.id"), nullable=False),
    Column("status", Text, nullable=False),
    Column("storage_backend", Text, nullable=False),
    Column("object_key", Text, nullable=False),
    Column("mime", Text, nullable=False),
    Column("sha256", Text, nullable=False),
    Column("size", Integer, nullable=False),
    Column("upload_key", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("draft_id", Uuid, ForeignKey("order_drafts.id")),
    Column("failure_message", Text),
    Column("attempt", Uuid),
)

transcripts = Table(
    "recording_transcripts",
    metadata,
    Column("recording_id", Uuid, ForeignKey("recordings.id"), primary_key=True),
    Column("version", Integer, primary_key=True),
    Column("source", Text, nullable=False),
    Column("text", Text, nullable=False),
    Column("language", Text),
    Column("segments", JSONB, nullable=False),
)
audit = Table(
    "recording_audit",
    metadata,
    Column("id", BigInteger, primary_key=True),
    Column("recording_id", Uuid, ForeignKey("recordings.id")),
    Column("user_id", Uuid, ForeignKey("users.id")),
    Column("action", Text, nullable=False),
    Column("at", DateTime(timezone=True), nullable=False),
)
