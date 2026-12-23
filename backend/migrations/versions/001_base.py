"""Local operator accounts and single-owner webcam registry."""

import time

import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""CREATE TABLE users(id TEXT PRIMARY KEY,login TEXT UNIQUE NOT NULL COLLATE NOCASE,
    password TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('ADMIN','SUPERVISOR','VIEWER')),
    created REAL NOT NULL,enabled INTEGER NOT NULL DEFAULT 1)""")
    op.execute("""CREATE TABLE auth_sessions(token TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),
    csrf TEXT NOT NULL,expires REAL NOT NULL)""")
    op.execute(
        """CREATE TABLE audit_logs(id INTEGER PRIMARY KEY,actor TEXT, action TEXT NOT NULL,target TEXT,created REAL NOT NULL)"""
    )
    op.execute("""CREATE TABLE cameras(id TEXT PRIMARY KEY,name TEXT NOT NULL,location TEXT NOT NULL,
    device INTEGER NOT NULL,width INTEGER NOT NULL,height INTEGER NOT NULL,fps INTEGER NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1, archived INTEGER NOT NULL DEFAULT 0,
    created REAL NOT NULL,updated REAL NOT NULL)""")
    op.execute("CREATE UNIQUE INDEX active_device ON cameras(device) WHERE archived=0")
    op.get_bind().execute(
        sa.text("""INSERT INTO cameras(id,name,location,device,width,height,fps,created,updated)
    VALUES('local','Laptop webcam','Local workstation',0,1280,720,20,:t,:t)"""),
        {"t": time.time()},
    )
    op.execute("""CREATE TABLE monitoring_sessions(id TEXT PRIMARY KEY,camera TEXT NOT NULL REFERENCES cameras(id),
    started REAL NOT NULL,ended REAL,reason TEXT)""")
    op.execute("""CREATE TABLE camera_health_logs(id INTEGER PRIMARY KEY,camera TEXT REFERENCES cameras(id),
    state TEXT,reason TEXT,created REAL NOT NULL)""")


def downgrade():
    raise RuntimeError("Restore a backup to avoid losing users and camera data.")
