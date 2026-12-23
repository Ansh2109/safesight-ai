import logging
import threading
import time
from collections import Counter, deque
from datetime import UTC, datetime

import cv2

from . import incidents, rules, safety
from .database import tx
from .inference import Tracker, detector

clock = time.monotonic


class Analysis:
    def __init__(self, feed):
        self.feed = feed
        self.stats = {"state": "Loading"}
        self.image = None
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.session = feed.sid
        self.ready = threading.Event()
        self.reset()

    def reset(self):
        self.episodes = safety.Episodes(self.feed.id, self.session)
        self.previous_items = {}
        self.image = None
        self.times = deque(maxlen=40)
        self.inferences = deque(maxlen=40)
        self.last_sample = None
        self.prev = 0
        self.skipped = 0

    def run(self):
        try:
            detector.load()
            tracker = Tracker()
            self.ready.set()
            refresh = 0
            current = None
            while not self.feed.cancel.is_set():
                # Clear before reading so arrivals during inference wake the
                # next pass. A timeout still detects a stalled camera.
                self.feed.analysis_frame.clear()
                frame = self.feed.raw
                if self.feed.sid != self.session:
                    incidents.interrupt(self.session, "Camera session changed")
                    self.session = self.feed.sid
                    self.reset()
                    tracker = Tracker()
                if frame is None or clock() - frame[2] > 1 or frame[4]:
                    if self.prev:
                        incidents.interrupt(self.session, "Camera lost or degraded")
                        self.reset()
                        tracker.reset()
                    self.stats = {"state": "Paused", "warning": "Waiting for clear, fresh video."}
                    self.feed.analysis_frame.wait(0.1)
                    continue
                if self.prev == frame[0]:
                    self.feed.analysis_frame.wait(0.1)
                    continue
                if clock() > refresh:
                    settings = rules.settings(self.feed.id)
                    if settings["revision"] != current:
                        if current is not None:
                            incidents.interrupt(self.session, "Safety rules changed")
                            self.reset()
                            tracker.reset()
                        current = settings["revision"]
                        zones = settings["zones"]
                    refresh = clock() + 0.4
                seq, wall, stamp, img, _, source_session, media = frame
                if source_session != self.session:
                    continue
                if any(z["enabled"] and not safety.calibrated(z, img.shape) for z in zones):
                    if self.prev:
                        incidents.interrupt(self.session, "Camera geometry changed")
                        self.reset()
                        tracker.reset()
                    self.stats = {
                        "state": "Paused",
                        "warning": "Camera aspect ratio changed. Check and save each affected safety zone.",
                    }
                    self.feed.cancel.wait(0.1)
                    continue
                if self.prev:
                    self.skipped += max(0, seq - self.prev - 1)
                self.prev = seq
                boxes, ms = detector.predict(img, settings["policy"].get("profile", "manual"))
                current_frame = self.feed.raw
                if (
                    self.feed.cancel.is_set()
                    or current_frame is None
                    or current_frame[4]
                    or self.feed.sid != self.session
                    or clock() - stamp > 1
                ):
                    continue
                tracks = tracker.update(boxes, img)
                people, obs = safety.evaluate(
                    img,
                    tracks,
                    boxes,
                    zones,
                    settings["policy"],
                    tracker.visible,
                    self.previous_items,
                )
                label = (f"RECORDING {media:.2f}s   " if media is not None else "") + (
                    datetime.fromtimestamp(wall, UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
                    + "   "
                    + self.feed.c["name"]
                )
                image = safety.annotate(img, people, zones, label)
                observation_time = media if media is not None else stamp
                self.episodes.tick(
                    obs,
                    (seq, wall, observation_time, *frame[3:]),
                    image,
                    {**settings, "source": self.feed.c["source"]},
                )
                if (
                    self.last_sample is None or observation_time - self.last_sample >= 1
                ) and people:
                    counts = Counter(t[k]["state"] for t in people for k in ["helmet", "vest"])
                    with tx() as q:
                        q(
                            """INSERT INTO samples(camera,session,created,compliant,violation,unknown,source)
                        VALUES(:c,:s,:t,:a,:b,:u,:source)""",
                            source=self.feed.c["source"],
                            c=self.feed.id,
                            s=self.session,
                            t=wall,
                            a=counts["COMPLIANT"],
                            b=counts["VIOLATION"],
                            u=counts["UNKNOWN"],
                        )
                    self.last_sample = observation_time
                ok, jpg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 84])
                if not ok:
                    raise OSError("JPEG encoding failed")
                self.image = (*frame[:3], jpg.tobytes(), source_session)
                self.times.append(clock())
                self.inferences.append(ms)
                fps = (
                    round((len(self.times) - 1) / (self.times[-1] - self.times[0]), 1)
                    if len(self.times) > 1
                    else None
                )
                self.stats = {
                    "state": "Running",
                    "workers": people,
                    "inference_ms": ms,
                    "mean_inference_ms": round(sum(self.inferences) / len(self.inferences), 1),
                    "analysis_fps": fps,
                    "skipped": self.skipped,
                    "revision": current,
                    "frame": seq,
                    "profile": settings["policy"].get("profile", "manual"),
                    "processed_ms": round(1000 * (clock() - stamp)),
                    "pending": sum("id" not in v for v in self.episodes.open.values()),
                }
        except Exception:
            logging.getLogger(__name__).exception("Analysis unavailable")
            self.image = None
            self.stats = {
                "state": "Unavailable",
                "warning": "Analysis stopped. Check logs and restart monitoring.",
            }
        finally:
            incidents.interrupt(
                self.session,
                "Monitoring stopped" if self.feed.cancel.is_set() else "Analysis failed",
            )

    def latest(self):
        image = self.image
        if (
            image
            and image[4] == self.feed.sid
            and clock() - image[2] < 1
            and self.feed.state in ("Live", "Playback")
            and not self.feed.cancel.is_set()
        ):
            return image

    def status(self):
        report = self.stats
        if report["state"] == "Running" and not self.latest():
            report = {"state": "Paused", "warning": "No fresh results"}
        return {**detector.status, **report}
