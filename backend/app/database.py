import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, text

ROOT = Path(__file__).resolve().parents[2]
HOME = Path(os.getenv("SS_HOME", ROOT / "storage")).resolve()
HOME.mkdir(parents=True, exist_ok=True)
MEDIA = HOME / "snapshots"
MEDIA.mkdir(exist_ok=True)
engine = create_engine(
    "sqlite:///" + (HOME / "safesight.sqlite").as_posix(), connect_args={"timeout": 4}
)


@event.listens_for(engine, "connect")
def configure(db, _):
    db.execute("PRAGMA foreign_keys=ON")
    if sqlite3.sqlite_version_info >= (3, 51, 3):
        db.execute("PRAGMA journal_mode=WAL")


def migrate():
    cfg = Config()
    cfg.set_main_option("script_location", str(ROOT / "backend/migrations"))
    with engine.begin() as db:
        cfg.attributes["connection"] = db
        command.upgrade(cfg, "head")


@contextmanager
def tx():
    with engine.begin() as conn:
        yield lambda query, **params: conn.execute(text(query), params)


def rows(query, **params):
    with tx() as q:
        return [dict(r) for r in q(query, **params).mappings()]


def first(query, **params):
    result = rows(query, **params)
    return result[0] if result else None


def uid():
    return uuid4().hex


def audit(q, user, action, target=""):
    q(
        "INSERT INTO audit_logs(actor,action,target,created) VALUES(:a,:b,:c,:d)",
        a=user,
        b=action,
        c=target,
        d=time.time(),
    )


if __name__ == "__main__":
    migrate()
