"""Source identity and immutable recording position for incident evidence."""

from alembic import op

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("ALTER TABLE cameras ADD COLUMN source TEXT NOT NULL DEFAULT 'webcam'")
    op.execute("ALTER TABLE cameras ADD COLUMN input_key TEXT NOT NULL DEFAULT ''")
    op.execute("ALTER TABLE incidents ADD COLUMN source TEXT NOT NULL DEFAULT 'webcam'")
    op.execute("ALTER TABLE incidents ADD COLUMN media_time REAL")
    op.execute("ALTER TABLE samples ADD COLUMN source TEXT NOT NULL DEFAULT 'webcam'")
    op.execute("DROP INDEX active_device")
    op.execute(
        "CREATE UNIQUE INDEX active_device ON cameras(device) WHERE archived=0 AND source='webcam'"
    )
    op.execute(
        "CREATE UNIQUE INDEX active_input ON cameras(source,input_key) WHERE archived=0 AND source!='webcam'"
    )


def downgrade():
    raise RuntimeError("Restore a backup to preserve camera references.")
