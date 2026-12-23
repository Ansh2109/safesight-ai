"""Optional repeatability test on actual detections, isolated from operator records.
Still-image repetitions only test the tracker/rules wiring, never motion accuracy.
"""

import os
import time
from zipfile import ZipFile

import cv2
import numpy as np
import pytest
from sqlalchemy import text

from app import rules, safety
from app.database import ROOT, migrate, rows, tx, uid
from app.inference import Tracker, detector


@pytest.mark.real_model
@pytest.mark.skipif(
    os.getenv("SS_DATASET") != "1", reason="Requires public labelled dataset and pinned models"
)
def test_ppe_confirmations_from_validation_split():
    migrate()
    from app.database import engine

    with engine.connect() as conn:
        assert not conn.execute(text("SELECT 1 FROM incidents")).first()
    detector.load()
    needed = {"Missing helmet", "Missing vest", "Multiple", "Both present"}
    with ZipFile(ROOT / ".cache/construction-ppe.zip") as z:
        for path in sorted(z.namelist()):
            if "/images/val/" not in path or not path.endswith(".jpg"):
                continue
            img = cv2.imdecode(np.frombuffer(z.read(path), np.uint8), 1)
            tracker = Tracker()
            dets, _ = detector.predict(img, "balanced")
            tracks = tracker.update(dets, img)
            current = rules.settings("local")
            people, obs = safety.evaluate(img, tracks, dets, [], current["policy"], tracker.visible)
            found = {k[1] for k, v in obs.items() if v[0] == "VIOLATION"}
            if len(tracks) > 1:
                found.add("Multiple")
            if any(p["helmet"]["state"] == p["vest"]["state"] == "COMPLIANT" for p in people):
                found.add("Both present")
            if not found & needed:
                continue
            sid = uid()
            with tx() as q:
                q(
                    "INSERT INTO monitoring_sessions(id,camera,started) VALUES(:id,'local',:t)",
                    id=sid,
                    t=time.time(),
                )
            logic = safety.Episodes("local", sid)
            t0 = time.monotonic()
            seq = 0
            while time.monotonic() - t0 < 2.5:
                frame = (seq, time.time(), time.monotonic())
                dets, _ = detector.predict(img, "balanced")
                next_tracks = tracker.update(dets, img)
                assert set(tracks) == set(next_tracks)
                people, obs = safety.evaluate(
                    img, next_tracks, dets, [], current["policy"], tracker.visible
                )
                logic.tick(
                    obs,
                    frame,
                    safety.annotate(img, people, [], "Repeated validation image"),
                    current,
                )
                seq += 1
                time.sleep(0.08)
            saved = rows("SELECT * FROM incidents WHERE session=:s", s=sid)
            assert all(r["evidence"] for r in saved)
            assert len({(r["category"], r["track"]) for r in saved}) == len(saved)
            assert found - {"Multiple", "Both present"} == {r["category"] for r in saved}
            print(path, found, len(tracks), "tracks", seq, "passes", len(saved), "incidents")
            needed -= found
            if not needed:
                break
    assert not needed
