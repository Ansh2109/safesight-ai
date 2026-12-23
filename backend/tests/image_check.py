"""Opt-in system test. Only use stored validation photographs in Playwright's scratch database."""

import time
from zipfile import ZipFile

import cv2
import numpy as np

from app import incidents, rules, safety
from app.database import HOME, ROOT, tx, uid
from app.inference import Tracker, detector


def run():
    if HOME.parent != ROOT / ".cache/temp" or not HOME.name.startswith("browser-"):
        raise RuntimeError("Isolated browser test required")
    detector.load()
    sid = uid()
    user = {"login": "validation fixture"}
    zone = rules.create(
        rules.Zone(
            camera="local",
            revision=rules.settings("local")["revision"],
            name="Validation frame",
            points=[(0.01, 0.01), (0.99, 0.01), (0.99, 0.99), (0.01, 0.99)],
        ),
        user,
    )
    settings = rules.settings("local")
    with tx() as q:
        q(
            "INSERT INTO monitoring_sessions(id,camera,started) VALUES(:id,'local',:t)",
            id=sid,
            t=time.time(),
        )
    with ZipFile(ROOT / ".cache/construction-ppe.zip") as z:
        for i, path in enumerate(sorted(z.namelist())):
            if "/images/val/" not in path or not path.endswith(".jpg"):
                continue
            img = cv2.imdecode(np.frombuffer(z.read(path), np.uint8), 1)
            tracker = Tracker()
            dets, _ = detector.predict(img, settings["policy"]["profile"])
            tracks = tracker.update(dets, img)
            people, obs = safety.evaluate(
                img, tracks, dets, [zone], settings["policy"], tracker.visible
            )
            if not any(k[1] == "Restricted entry" and v[0] == "VIOLATION" for k, v in obs.items()):
                continue
            print("Validation split, file:", path, "tracks:", len(tracks))
            image = safety.annotate(img, people, [zone], "Offline validation image")
            logic = safety.Episodes("local", sid)
            logic.tick(obs, (i, time.time(), time.monotonic()), image, settings)
            assert any("id" in e for e in logic.open.values())
            incidents.interrupt(sid)
            with tx() as q:
                q(
                    "UPDATE monitoring_sessions SET ended=:t,reason='offline test' WHERE id=:id",
                    t=time.time(),
                    id=sid,
                )
            rules.archive(zone["id"], settings["revision"], user)
            return
    raise RuntimeError("No reliable workers in validation images")


if __name__ == "__main__":
    run()
