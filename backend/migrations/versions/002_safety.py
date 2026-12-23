from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    for ddl in [
        """CREATE TABLE rules(camera TEXT REFERENCES cameras(id),revision INTEGER,policy TEXT NOT NULL,created REAL,PRIMARY KEY(camera,revision))""",
        """CREATE TABLE zones(id TEXT PRIMARY KEY,camera TEXT REFERENCES cameras(id),data TEXT NOT NULL,revision INTEGER,archived INTEGER DEFAULT 0)""",
        """CREATE TABLE incidents(id TEXT PRIMARY KEY,camera TEXT REFERENCES cameras(id),session TEXT REFERENCES monitoring_sessions(id),track INTEGER,category TEXT,zone TEXT,zone_name TEXT,priority TEXT,confidence REAL,reason TEXT,model TEXT,revision INTEGER,observed REAL,confirmed REAL,frame INTEGER,state TEXT,changed REAL,ack TEXT,disposition TEXT,evidence TEXT,version INTEGER DEFAULT 1)""",
        "CREATE INDEX incident_time ON incidents(camera,confirmed DESC)",
        """CREATE TABLE incident_reviews(id INTEGER PRIMARY KEY,incident TEXT REFERENCES incidents(id),actor TEXT,decision TEXT,notes TEXT,created REAL)""",
        """CREATE TABLE events(seq INTEGER PRIMARY KEY AUTOINCREMENT,incident TEXT REFERENCES incidents(id),action TEXT,created REAL)""",
        """CREATE TABLE samples(id INTEGER PRIMARY KEY,camera TEXT REFERENCES cameras(id),session TEXT,created REAL,compliant INTEGER,violation INTEGER,unknown INTEGER)""",
        "CREATE INDEX sample_time ON samples(camera,created)",
    ]:
        op.execute(ddl)


def downgrade():
    raise RuntimeError("Restore a copy to preserve evidence history.")
