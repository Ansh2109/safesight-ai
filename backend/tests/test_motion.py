"""Opt-in public recording test. Use media timestamps, no live input or operator records."""

import hashlib
import os
from collections import defaultdict

import cv2
import pytest

from app import rules, safety
from app.database import ROOT, migrate, rows, tx, uid
from app.inference import Tracker, detector


@pytest.mark.real_model
@pytest.mark.skipif(
    os.getenv("SS_MOTION") != "1", reason="Requires the public street clip and models"
)
def test_motion_and_crossing():
    source = ROOT / ".cache/street.webm"
    assert (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == "df6ef7dfbd4033f639d8cebd71cb5af50706b7cc8eb91bc3c836d0c15aeb21ad"
    )
    migrate()
    sid = uid()
    with tx() as q:
        q("INSERT INTO monitoring_sessions(id,camera,started) VALUES(:s,'local',0)", s=sid)
    # This narrow test strip is deliberately chosen on this recording. It is
    # a regression check for coordinates and timing, not a labelled hazard.
    zone = rules.create(
        rules.Zone(
            camera="local",
            name="Test strip",
            revision=0,
            points=[
                (x / 1280, y / 720) for x, y in [(297, 550), (309, 550), (309, 626), (297, 626)]
            ],
        ),
        {"login": "motion-test"},
    )
    settings = rules.update("local", 1, rules.Policy(required=[]), {"login": "motion-test"})
    detector.load()
    tracker = Tracker()
    episodes = safety.Episodes("local", sid)
    stream = cv2.VideoCapture(str(source))
    paths = defaultdict(list)
    try:
        rate = stream.get(cv2.CAP_PROP_FPS)
        assert 29 < rate < 31
        for seq in range(1, 109):
            assert stream.grab()
            if seq % 3:
                continue
            ok, image = stream.retrieve()
            assert ok and image.shape[:2] == (720, 1280)
            boxes, _ = detector.predict(image)
            tracks = tracker.update(boxes, image)
            workers, obs = safety.evaluate(
                image, tracks, boxes, [zone], settings["policy"], tracker.visible
            )
            for (number, _, _), (state, _, _) in obs.items():
                paths[number].append(state)
            at = (seq - 1) / rate
            episodes.tick(
                obs,
                (seq, at, at),
                safety.annotate(image, workers, [zone], "Offline movement test"),
                settings,
            )
    finally:
        stream.release()
    long_tracks = sum(len(path) >= 30 for path in paths.values())
    assert long_tracks >= 2
    cases = rows("SELECT * FROM incidents WHERE session=:s", s=sid)
    assert len(cases) == 1
    case = cases[0]
    path = paths[case["track"]]
    print("IDs in 30+ samples:", long_tracks, "entry frame:", case["frame"], "end:", case["state"])
    print("Floor observations:", path)
    entry = path.index("VIOLATION")
    assert "COMPLIANT" in path[:entry] and path[-1] == "COMPLIANT"
    assert case["category"] == "Restricted entry" and case["state"] == "RESOLVED"
    assert case["zone"] == zone["id"] and case["evidence"]
