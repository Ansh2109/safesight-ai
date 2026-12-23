"""Isolated incident lifecycle, evidence, migration and human review checks."""

import time
from datetime import UTC, datetime

import cv2
import numpy as np
import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import incidents, rules, safety
from app.database import MEDIA, ROOT, engine, first, migrate, rows, tx, uid
from app.main import app

actor = {"login": "reviewer"}
start = 1_800_000_000
image = np.full((100, 140, 3), 63, np.uint8)


def scenario():
    migrate()
    sid = uid()
    with tx() as q:
        q(
            "INSERT INTO monitoring_sessions(id,camera,started) VALUES(:s,'local',:t)",
            s=sid,
            t=start,
        )
    zone = rules.create(
        rules.Zone(
            camera="local",
            name="Test floor",
            revision=0,
            points=[(0.1, 0.1), (0.8, 0.1), (0.8, 0.8), (0.1, 0.8)],
        ),
        actor,
    )
    settings = rules.update("local", 1, rules.Policy(cooldown=5), actor)
    logic = safety.Episodes("local", sid)
    key = (7, "Restricted entry", zone["id"])

    def tick(at, state="VIOLATION", seq=None, pixels=image, sess=sid):
        obs = {} if state is None else {key: (state, 0.85, zone)}
        logic.tick(
            obs,
            (round(at * 100) if seq is None else seq, start + at, at, pixels, "", sess),
            pixels,
            settings,
        )

    return tick, zone, settings, sid


def test_visibility_gaps_resume_same_id_then_clear_and_reenter():
    tick, _, _, _ = scenario()
    tick(0)
    original = first("SELECT * FROM incidents")
    id = original["id"]
    tick(0.4)
    tick(2.5, None)
    assert incidents.case(id)["state"] == "REVIEW_REQUIRED"
    assert incidents.case(id)["resolved"] is None
    tick(2.6)
    assert incidents.case(id)["state"] == "ACTIVE"
    tick(3, "COMPLIANT")
    tick(3.4, "UNKNOWN")
    for t in (3.7, 4.2):
        tick(t, "COMPLIANT")
    assert incidents.case(id)["state"] == "ACTIVE"
    tick(4.7, "COMPLIANT")
    case = incidents.detail(id, actor)
    assert case["resolved"] == start + 4.7 and case["last_observed"] == start + 2.6
    assert [e["action"] for e in case["history"]] == [
        "confirmed",
        "REVIEW_REQUIRED",
        "ACTIVE",
        "RESOLVED",
    ]
    assert case["history"][1]["reason"] == "Track lost"
    tick(4.8)
    assert len(rows("SELECT * FROM incidents")) == 2
    assert len(rows("SELECT * FROM events WHERE action='confirmed'")) == 2


def test_no_duplicate_and_reminders_end_at_ack():
    tick, zone, settings, sid = scenario()
    tick(0)
    tick(0.5, seq=0)
    tick(0.6, sess="wrong-session")
    original = first("SELECT * FROM incidents")
    assert original["last_observed"] == start
    logic = safety.Episodes("local", sid)
    logic.tick(
        {(7, "Restricted entry", zone["id"]): ("VIOLATION", 0.9, zone)},
        (3, start + 1, 1),
        image,
        settings,
    )
    assert len(rows("SELECT * FROM incidents")) == 1
    for t in range(1, 12):
        tick(t / 2)
    assert len(rows("SELECT * FROM events WHERE action='reminder'")) == 1
    id = original["id"]
    incidents.ack(id, actor)
    incidents.ack(id, actor)
    for t in range(12, 24):
        tick(t / 2)
    case = incidents.detail(id, actor)
    assert case["ack_at"] and case["last_observed"] == start + 11.5
    assert [e["action"] for e in case["history"]] == ["confirmed", "reminder", "acknowledged"]


def test_exact_confirmation_jpeg_and_tampering():
    _, zone, settings, sid = scenario()
    logic = safety.Episodes("local", sid)
    key = (3, "Missing helmet", "")
    for i, t in enumerate([0, 0.5, 1.6, 2.1, 2.6, 3.1, 3.6]):
        pixels = np.full_like(image, i * 25)
        logic.tick({key: ("VIOLATION", 0.8, zone)}, (i, start + t, t), pixels, settings)
    row = first("SELECT * FROM incidents")
    assert row["observed"] == start + 1.6 and row["confirmed"] == start + 3.1 and row["frame"] == 5
    filename = MEDIA / row["evidence"]
    assert filename.name.startswith(
        datetime.fromtimestamp(start + 3.1, UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    )
    encoded = incidents.photo(row["id"], actor).body
    assert np.all(cv2.imdecode(np.frombuffer(encoded, np.uint8), 1) == 125)
    assert incidents.detail(row["id"], actor)["integrity"] == "Verified"
    rules.archive(zone["id"], settings["revision"], actor)
    assert incidents.detail(row["id"], actor)["context"]["zones"][0]["points"] == zone["points"]
    filename.write_bytes(encoded[:25] + bytes([encoded[25] ^ 1]) + encoded[26:])
    assert "integrity" in incidents.detail(row["id"], actor)["evidence_error"]
    with pytest.raises(HTTPException) as caught:
        incidents.photo(row["id"], actor)
    assert caught.value.status_code == 404


def test_failed_sync_and_failed_database_cleanup(monkeypatch):
    tick, _, _, _ = scenario()
    before = set(MEDIA.iterdir())

    def fail(*_args):
        raise OSError("test write failure")

    with monkeypatch.context() as patch:
        patch.setattr(incidents.evidence.os, "fsync", fail)
        tick(0)
    row = first("SELECT * FROM incidents")
    assert row["state"] == "ACTIVE" and row["evidence"] is None
    assert "write failed" in row["evidence_error"]
    assert set(MEDIA.iterdir()) == before
    tick(2.5, "UNKNOWN")
    incidents.review(
        row["id"], incidents.Review(version=2, decision="Close", notes="Checked separately"), actor
    )
    monkeypatch.setattr(incidents, "emit", fail)
    with pytest.raises(OSError):
        tick(2.6)
    assert set(MEDIA.iterdir()) == before
    assert (
        len(rows("SELECT * FROM incidents")) == 1 and incidents.case(row["id"])["resolved"] is None
    )


def test_permissions_review_and_restart():
    credentials = {"login": "reviewer", "password": "only-for-test-runs"}
    with TestClient(app, base_url="http://127.0.0.1:8000/api/v1/") as client:
        client.headers["x-safesight"] = "1"
        client.headers["x-csrf-token"] = client.post("auth/setup", json=credentials).json()["csrf"]
        tick, _, _, _ = scenario()
        tick(0)
        case = client.get("incidents").json()[0]
        path = "incidents/" + case["id"]
        opinion = {"decision": "Insufficient visibility", "notes": "Check lighting", "version": 1}
        assert client.post(path + "/reviews", json=opinion).is_success
        assert client.post(path + "/reviews", json=opinion).status_code == 409
        assert len(client.get("incidents?disposition=Insufficient%20visibility").json()) == 1
        assert client.get("incidents?disposition=Confirmed").json() == []
        jpeg = client.get(path + "/evidence").content
        with tx() as q:
            q("UPDATE users SET role='VIEWER'")
        for suffix in ("", "/evidence"):
            assert client.get(path + suffix).status_code == 403
        assert client.post(path + "/acknowledge").status_code == 403
        with tx() as q:
            q("UPDATE users SET role='ADMIN'")
    with TestClient(app, base_url="http://127.0.0.1:8000/api/v1/") as client:
        assert client.get(path).status_code == 401
        client.headers["x-safesight"] = "1"
        assert client.post("auth/login", json=credentials).is_success
        assert client.get(path + "/evidence").content == jpeg
        case = client.get(path).json()
        assert (
            case["state"] == "REVIEW_REQUIRED"
            and case["history"][-1]["reason"] == "Service restarted"
        )
        assert case["reviews"][0]["notes"] == "Check lighting"


def test_existing_database_upgrade_preserves_legacy_history():
    cfg = Config()
    cfg.set_main_option("script_location", str(ROOT / "backend/migrations"))
    with engine.begin() as db:
        cfg.attributes["connection"] = db
        command.upgrade(cfg, "002")
    with tx() as q:
        q(
            "INSERT INTO incidents(id,camera,changed,state) VALUES('legacy','local',:at,'RESOLVED')",
            at=time.time(),
        )
    migrate()
    case = incidents.detail("legacy", actor)
    assert case["resolved"] == case["changed"] and case["last_observed"] is None
    assert first("PRAGMA integrity_check")["integrity_check"] == "ok"
