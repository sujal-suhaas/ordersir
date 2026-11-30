"""Create restaurant identity, menus and tables."""

from alembic import op

revision = "0001_restaurant_entry"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.execute("""
        CREATE TABLE app_settings (
            key text PRIMARY KEY,
            value text NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE restaurants (
            id uuid PRIMARY KEY,
            name text NOT NULL
        )
    """)
    op.execute("""
        CREATE TABLE users (
            id uuid PRIMARY KEY,
            restaurant_id uuid NOT NULL REFERENCES restaurants(id),
            identifier text NOT NULL UNIQUE,
            name text NOT NULL,
            role text NOT NULL CHECK (role IN ('owner','manager','waiter','kitchen')),
            credential_hash text NOT NULL,
            is_demo boolean NOT NULL DEFAULT false,
            is_active boolean NOT NULL DEFAULT true,
            failed_attempts integer NOT NULL DEFAULT 0,
            locked_until timestamptz
        )
    """)
    op.execute("""
        CREATE INDEX users_restaurant_idx ON users(restaurant_id)
    """)
    op.execute("""
        CREATE TABLE auth_sessions (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            refresh_hash text NOT NULL UNIQUE,
            expires_at timestamptz NOT NULL
        )
    """)
    op.execute("""
        CREATE INDEX auth_sessions_user_idx ON auth_sessions(user_id)
    """)
    op.execute("""
        CREATE TABLE menu_items (
            id uuid PRIMARY KEY,
            restaurant_id uuid NOT NULL REFERENCES restaurants(id),
            names jsonb NOT NULL,
            aliases jsonb NOT NULL,
            category text NOT NULL,
            price_paise integer NOT NULL CHECK (price_paise >= 0),
            available boolean NOT NULL DEFAULT true
        )
    """)
    op.execute("""
        CREATE INDEX menu_items_restaurant_idx ON menu_items(restaurant_id)
    """)
    op.execute("""
        CREATE TABLE restaurant_tables (
            id uuid PRIMARY KEY,
            restaurant_id uuid NOT NULL REFERENCES restaurants(id),
            label text NOT NULL,
            capacity integer NOT NULL CHECK (capacity > 0),
            UNIQUE(restaurant_id,label)
        )
    """)


def downgrade():
    for name in (
        "restaurant_tables",
        "menu_items",
        "auth_sessions",
        "users",
        "restaurants",
        "app_settings",
    ):
        op.drop_table(name)
