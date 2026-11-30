"""Persist reviewed drafts, orders and their delivery cursor."""

from alembic import op

revision = "0002_first_ticket"
down_revision = "0001_restaurant_entry"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE table_sessions (
            id UUID NOT NULL,
            restaurant_id UUID NOT NULL,
            table_id UUID NOT NULL,
            waiter_id UUID NOT NULL,
            guest_count INTEGER NOT NULL,
            status TEXT NOT NULL,
            started_at TIMESTAMP WITH TIME ZONE NOT NULL,
            ended_at TIMESTAMP WITH TIME ZONE,
            PRIMARY KEY (id),
            CHECK (guest_count > 0),
            FOREIGN KEY(restaurant_id) REFERENCES restaurants (id),
            FOREIGN KEY(table_id) REFERENCES restaurant_tables (id),
            FOREIGN KEY(waiter_id) REFERENCES users (id)
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX one_active_session_per_table ON table_sessions (table_id) WHERE status = 'active'
    """)
    op.execute("""
        CREATE TABLE order_drafts (
            id UUID NOT NULL,
            restaurant_id UUID NOT NULL,
            session_id UUID NOT NULL,
            recording_id UUID,
            source TEXT NOT NULL,
            text TEXT NOT NULL,
            status TEXT NOT NULL,
            revision INTEGER NOT NULL,
            proposed_operations JSONB NOT NULL,
            operations JSONB NOT NULL,
            issues JSONB NOT NULL,
            expected_tickets JSONB NOT NULL,
            created_at TIMESTAMP WITH TIME ZONE NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(restaurant_id) REFERENCES restaurants (id),
            FOREIGN KEY(session_id) REFERENCES table_sessions (id)
        )
    """)
    op.execute("""
        CREATE TABLE orders (
            id UUID NOT NULL,
            restaurant_id UUID NOT NULL,
            session_id UUID NOT NULL,
            display_number TEXT NOT NULL,
            confirmed_at TIMESTAMP WITH TIME ZONE NOT NULL,
            source TEXT NOT NULL,
            status TEXT NOT NULL,
            version INTEGER NOT NULL,
            items JSONB NOT NULL,
            unacknowledged_changes JSONB NOT NULL,
            PRIMARY KEY (id),
            FOREIGN KEY(restaurant_id) REFERENCES restaurants (id),
            FOREIGN KEY(session_id) REFERENCES table_sessions (id)
        )
    """)
    op.execute("""
        CREATE INDEX orders_restaurant_session ON orders (restaurant_id, session_id)
    """)
    op.execute("""
        CREATE TABLE event_outbox (
            seq BIGSERIAL NOT NULL,
            id UUID NOT NULL,
            restaurant_id UUID NOT NULL,
            type TEXT NOT NULL,
            occurred_at TIMESTAMP WITH TIME ZONE NOT NULL,
            session_id UUID,
            table_id UUID,
            draft_id UUID,
            order_id UUID,
            version INTEGER,
            PRIMARY KEY (seq),
            UNIQUE (id),
            FOREIGN KEY(restaurant_id) REFERENCES restaurants (id),
            FOREIGN KEY(session_id) REFERENCES table_sessions (id),
            FOREIGN KEY(table_id) REFERENCES restaurant_tables (id),
            FOREIGN KEY(draft_id) REFERENCES order_drafts (id),
            FOREIGN KEY(order_id) REFERENCES orders (id)
        )
    """)
    op.execute("""
        CREATE INDEX outbox_restaurant_seq ON event_outbox (restaurant_id, seq)
    """)
    op.execute("""
        CREATE TABLE confirm_receipts (
            restaurant_id UUID NOT NULL,
            key TEXT NOT NULL,
            user_id UUID NOT NULL,
            draft_id UUID NOT NULL,
            request JSONB NOT NULL,
            result JSONB NOT NULL,
            PRIMARY KEY (restaurant_id, key),
            UNIQUE (draft_id),
            FOREIGN KEY(restaurant_id) REFERENCES restaurants (id),
            FOREIGN KEY(user_id) REFERENCES users (id),
            FOREIGN KEY(draft_id) REFERENCES order_drafts (id)
        )
    """)


def downgrade():
    for name in ("confirm_receipts", "event_outbox", "orders", "order_drafts", "table_sessions"):
        op.drop_table(name)
