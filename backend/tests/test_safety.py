import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import incidents, rules, safety
from app.database import first, tx, uid
from app.main import app

zone = {
    "camera": "local",
    "name": "Press",
    "revision": 0,
    "points": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]],
}
policy = rules.Policy().model_dump()
blank = np.zeros((400, 600, 3), np.uint8)


def test_geometry():
    for points in [
        [[0, 0], [1, 1], [0, 1], [1, 0]],
        [[0, 0], [0, 0], [0, 1]],
        [[0, 0], [1, 1], [2, 0]],
    ]:
        with pytest.raises(ValidationError):
            rules.Zone(**{**zone, "points": points})
    for y, state in [(310, "VIOLATION"), (360, "UNKNOWN"), (380, "COMPLIANT"), (399, "UNKNOWN")]:
        assert safety.membership([80, 20, 150, y], blank.shape, zone["points"]) == state


def test_ownership_and_unknown():
    tracks = {1: ([100, 40, 200, 360], 0.95), 2: ([220, 40, 320, 360], 0.98)}
    items = [
        [125, 45, 175, 92, 0.7, 3],
        [225, 42, 285, 87, 0.82, 7],
        [112, 115, 188, 202, 0.92, 9],
        [230, 205, 270, 250, 0.9, 3],
    ]
    workers, _ = safety.evaluate(blank, tracks, items, [], policy)
    assert [w["helmet"]["state"] for w in workers] == ["COMPLIANT", "VIOLATION"]
    assert [w["vest"]["state"] for w in workers] == ["VIOLATION", "UNKNOWN"]
    workers, _ = safety.evaluate(blank, tracks, items + [[125, 45, 175, 92, 0.7, 7]], [], policy)
    assert workers[0]["helmet"]["state"] == "UNKNOWN"
    tracks[2] = tracks[1]
    assert safety.association(tracks, items, 0.4) == {}


def test_duration(monkeypatch):
    saved = []

    def record(data, img):
        saved.append(data)
        return "test"

    changes = []
    monkeypatch.setattr(incidents, "confirm", record)
    monkeypatch.setattr(incidents, "transition", lambda i, s, *args: changes.append(s))
    monkeypatch.setattr(incidents, "observe", lambda updates, wall: None)
    engine = safety.Episodes("a", "b")

    def tick(now, state="VIOLATION"):
        engine.tick(
            {(1, "Missing helmet", ""): (state, 0.9, {})},
            (round(10 * now), now, now),
            blank,
            {"policy": policy, "revision": 0},
        )

    tick(0)
    tick(0.6)
    tick(0.9, "UNKNOWN")
    for t in [1, 1.5, 2]:
        tick(t)
    assert not saved
    tick(2.5)
    tick(3)
    assert len(saved) == 1
    for t in [3.1, 3.6, 4.2]:
        tick(t, "COMPLIANT")
    assert changes == ["RESOLVED"]
    for t in [5, 5.5, 6, 6.5]:
        tick(t)
    tick(9, "UNKNOWN")
    assert len(saved) == 2 and changes[-1] == "REVIEW_REQUIRED"


def test_incident_round_trip_and_review():
    with TestClient(app, base_url="http://127.0.0.1:8000/api/v1/") as c:
        c.headers["x-safesight"] = "1"
        assert c.get("incidents").status_code == 401
        path = "setup" if c.get("auth/status").json()["setup"] else "login"
        u = c.post("auth/" + path, json={"login": "alpha", "password": "for-tests-only"}).json()
        c.headers["x-csrf-token"] = u["csrf"]
        rev = c.get("settings?camera=local").json()["revision"]
        z = c.post("zones", json={**zone, "revision": rev}).json()
        assert "id" in z
        assert c.post("zones", json={**zone, "revision": rev}).status_code == 409
        sid = uid()
        with tx() as q:
            q(
                "INSERT INTO monitoring_sessions(id,camera,started) VALUES(:s,'local',:now)",
                s=sid,
                now=time.time(),
            )
        with c.websocket_connect(
            "ws://127.0.0.1:8000/api/v1/ws/events", headers={"origin": "http://127.0.0.1:8000"}
        ) as ws:
            assert "cursor" in ws.receive_json()
            logic = safety.Episodes("local", sid)
            for i in range(2):
                logic.tick(
                    {(1, "Restricted entry", z["id"]): ("VIOLATION", 0.84, z)},
                    (i, time.time(), i / 10),
                    blank,
                    rules.settings("local"),
                )
            event = ws.receive_json()
            assert event["action"] == "confirmed"
        path = "incidents/" + event["incident"]
        assert len(c.get("incidents").json()) == 1
        assert c.get(path + "/evidence").content.startswith(b"\xff\xd8")
        assert c.post(path + "/acknowledge").json()["ack"] == "alpha"
        assert (
            c.post(path + "/reviews", json={"version": 1, "decision": "Confirmed"}).status_code
            == 409
        )
        assert (
            c.post(path + "/reviews", json={"version": 2, "decision": "Confirmed"}).json()[
                "disposition"
            ]
            == "Confirmed"
        )
        summary = c.get("analytics/overview").json()
        assert summary["total"] == summary["reviewed"] == summary["active"] == 1
        assert summary["compliance"] is None
        assert c.get("reports/pdf").content.startswith(b"%PDF")
        assert event["incident"] in c.get("reports/csv").text
    with TestClient(app, base_url="http://127.0.0.1:8000/api/v1/") as c:
        assert c.get(path + "/evidence").status_code == 401
        case = incidents.case(event["incident"])
        assert case["state"] == "REVIEW_REQUIRED"
        assert (
            first("SELECT decision FROM incident_reviews WHERE incident=:id", id=case["id"])[
                "decision"
            ]
            == "Confirmed"
        )
