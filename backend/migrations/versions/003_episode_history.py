"""Keep existing cases intact. Unmeasured dates and checksums remain null."""

from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    for definition in (
        "last_observed REAL",
        "resolved REAL",
        "ack_at REAL",
        "context TEXT",
        "evidence_sha256 TEXT",
        "evidence_bytes INTEGER",
        "evidence_error TEXT",
        "episode_scope TEXT",
    ):
        op.execute("ALTER TABLE incidents ADD COLUMN " + definition)
    op.execute("ALTER TABLE events ADD COLUMN reason TEXT")
    op.execute("UPDATE incidents SET resolved=changed WHERE state='RESOLVED'")
    op.execute("""UPDATE incidents SET ack_at=(SELECT MIN(created) FROM events
        WHERE incident=incidents.id AND action='acknowledged') WHERE ack IS NOT NULL""")
    # Prior builds reused track numbers on reset. Do not collapse any old rows.
    op.execute("""CREATE UNIQUE INDEX one_open_episode ON incidents(camera,session,track,category,episode_scope)
        WHERE state IN ('ACTIVE','REVIEW_REQUIRED') AND episode_scope IS NOT NULL""")
    op.execute("CREATE INDEX incident_events ON events(incident,seq)")
    op.execute("CREATE INDEX incident_decisions ON incident_reviews(incident,id)")


def downgrade():
    raise RuntimeError("Restore a backup to preserve incident history.")
