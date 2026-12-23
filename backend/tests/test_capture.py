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
        assert info["reconnects"] == 1
        assert info["last_read"] is not None
        assert info["ai"]["state"] == "Off"
        assert info["capture_backend"] == "DirectShow"
        assert len(opened) == 2 and opened[0].closed
        assert info["state"] == "Degraded" and info["message"] == "Low light"
    finally:
        camera.stop("local", user)
    assert camera.stop("local", user)["state"] == "Stopped"
    assert opened[-1].closed


def test_stale_frames_and_previous_session_are_not_served(monkeypatch):
    monkeypatch.setattr(camera, "clock", lambda: 10)
    feed = camera.Feed({"id": "local"})
    feed.state = "Live"
    feed.raw = (1, 20, 9, None, "", feed.sid)
    feed.jpeg = (1, 20, 9, b"preview", feed.sid)
    assert feed.latest()[3] == b"preview"
    feed.jpeg = (1, 20, 7, b"stale", feed.sid)
    assert feed.latest() is None
    assert feed.status()["state"] == "Stale"
    feed.analysis.image = (1, 20, time.monotonic(), b"annotation", "old-session")
    feed.jpeg = (1, 20, 9, b"preview", "old-session")
    assert feed.latest() is None
    feed.raw = None
    feed.jpeg = (1, 20, 9, b"late", feed.sid)
    assert feed.latest() is None


def test_driver_repeats_do_not_advance_the_analysis_clock(monkeypatch):
    migrate()
    feed = camera.Feed(camera.config("local"), False)
    first_frame = np.full((240, 320, 3), 55, np.uint8)
    next_frame = first_frame.copy()
    next_frame[100, 70, 0] += 1

    class Source:
        backend = "unit"
        duration = position = None

        def open(self):
            pass

        def close(self):
            pass

    def repeated(owner, source):
        yield first_frame
        yield first_frame.copy()
        yield first_frame.copy()
        yield next_frame
        owner.cancel.set()

    monkeypatch.setattr(camera, "source_for", lambda *args: Source())
    monkeypatch.setattr(camera, "paced", repeated)
    feed.grab()
    assert feed.raw[0] == 2 and feed.raw[3] is next_frame
    assert feed.status()["duplicates"] == 2


def test_stop_interrupts_retry_even_if_camera_never_opened(monkeypatch):
    migrate()
    released = []

    class Blocked:
        def isOpened(self):
            return False

        def release(self):
            released.append(True)

    monkeypatch.setattr(camera.cv2, "VideoCapture", lambda *args: Blocked())
    user = {"login": "test"}
    camera.launch("local", user, False)
    try:
        end = time.monotonic() + 2
        while not released and time.monotonic() < end:
            time.sleep(0.01)
        info = camera.detail("local")
        assert released and info["state"] == "Retrying"
        assert info["size"] is None and info["retry_in"] is not None
    finally:
        camera.stop("local", user)
    assert "local" not in camera.owners
    assert first("SELECT COUNT(*) AS n FROM monitoring_sessions WHERE ended IS NULL")["n"] == 0


def test_evidence_failure_keeps_incident(monkeypatch):
    migrate()
    sid = uid()
    with tx() as q:
        q(
            "INSERT INTO monitoring_sessions(id,camera,started) VALUES(:id,'local',:now)",
            id=sid,
            now=time.time(),
        )
    monkeypatch.setattr(incidents.evidence.cv2, "imencode", lambda *args: (False, None))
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
