"""Unit tests for resource ownership and failure states. No hardware here."""

import time

import numpy as np

from app import camera, incidents
from app.database import first, migrate, tx, uid


def test_failure_retries_release_and_new_session(monkeypatch):
    migrate()
    opened = []

    class Source:
        def __init__(self, *args):
            self.closed = False
            self.count = 0
            opened.append(self)

        def set(self, *args):
            return True

        def isOpened(self):
            return True

        def read(self):
            self.count += 1
            if len(opened) == 1 and self.count > 1:
                return False, None
            return True, np.zeros((240, 320, 3), np.uint8)

        def release(self):
            self.closed = True

    monkeypatch.setattr(camera.cv2, "VideoCapture", Source)
    user = {"login": "test"}
    initial = camera.launch("local", user, False)
    try:
        assert initial["session"] == camera.launch("local", user, False)["session"]
        end = time.monotonic() + 4
        while time.monotonic() < end:
            info = camera.detail("local")
            if info["session"] != initial["session"] and info["size"]:
                break
            time.sleep(0.03)
        assert info["session"] != initial["session"]
        assert len(opened) == 2 and opened[0].closed
        assert info["state"] == "Degraded" and info["message"] == "Low light"
    finally:
        camera.stop("local", user)
    assert camera.stop("local", user)["state"] == "Stopped"
    assert opened[-1].closed


def test_evidence_failure_keeps_incident(monkeypatch):
    migrate()
    sid = uid()
    with tx() as q:
        q(
            "INSERT INTO monitoring_sessions(id,camera,started) VALUES(:id,'local',:now)",
            id=sid,
            now=time.time(),
        )
    monkeypatch.setattr(incidents.cv2, "imencode", lambda *args: (False, None))
    id = incidents.confirm(
        {
            "camera": "local",
            "session": sid,
            "track": 1,
            "category": "Missing vest",
            "zone": None,
            "zone_name": "Camera policy",
            "priority": "Medium",
            "confidence": 0.75,
            "reason": "Evidence failure test",
            "model": "unit test",
            "revision": 0,
            "observed": 1,
            "confirmed": 2,
            "frame": 1,
        },
        None,
    )
    assert incidents.detail(id, {})["evidence"] == "Unavailable"
    assert first("SELECT action FROM events WHERE incident=:id", id=id)["action"] == "confirmed"
