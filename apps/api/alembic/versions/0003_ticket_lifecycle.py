"""Keep a durable before/after record on committed kitchen change events."""

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "0003_ticket_lifecycle"
down_revision = "0002_first_ticket"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("event_outbox", Column("changes", JSONB))


def downgrade():
    op.drop_column("event_outbox", "changes")
