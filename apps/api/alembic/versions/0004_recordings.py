"""Private recording references, versioned transcripts, and access history."""

from alembic import op

revision = "0004_recordings"
down_revision = "0003_ticket_lifecycle"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE recordings (
            id uuid PRIMARY KEY, restaurant_id uuid NOT NULL REFERENCES restaurants(id),
            session_id uuid NOT NULL REFERENCES table_sessions(id), waiter_id uuid NOT NULL REFERENCES users(id),
            status text NOT NULL, storage_backend text NOT NULL CHECK (storage_backend IN ('local','supabase')),
            object_key text NOT NULL UNIQUE, mime text NOT NULL, sha256 text NOT NULL,
            size integer NOT NULL CHECK(size > 0), upload_key text NOT NULL, created_at timestamptz NOT NULL,
            draft_id uuid REFERENCES order_drafts(id), failure_message text, attempt uuid,
            UNIQUE(restaurant_id,waiter_id,upload_key)
        )
    """)
    op.execute(
        "CREATE INDEX recordings_work ON recordings(created_at) WHERE status IN ('uploaded','processing')"
    )
    op.execute("""
        CREATE TABLE recording_transcripts (
            recording_id uuid NOT NULL REFERENCES recordings(id), version integer NOT NULL CHECK(version > 0),
            source text NOT NULL, text text NOT NULL, language text, segments jsonb NOT NULL,
            PRIMARY KEY(recording_id,version)
        )
    """)
    op.execute("""
        CREATE TABLE recording_audit (
            id bigserial PRIMARY KEY, recording_id uuid NOT NULL REFERENCES recordings(id),
            user_id uuid NOT NULL REFERENCES users(id), action text NOT NULL, at timestamptz NOT NULL
        )
    """)


def downgrade():
    op.drop_table("recording_audit")
    op.drop_table("recording_transcripts")
    op.drop_table("recordings")
