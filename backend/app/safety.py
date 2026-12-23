"""Region attribution, policy merge and elapsed-time episode transitions."""

import cv2
import numpy as np

from . import incidents
from .association import association, thresholds
from .inference import MODEL

PRIORITY = ["Low", "Medium", "High", "Critical"]


def calibrated(zone, shape):
    aspect = zone.get("aspect")
    return not aspect or abs(shape[1] / shape[0] / aspect - 1) < 0.005


def membership(rect, shape, points):
    h, w = shape[:2]
    x, y, r, b = rect
    if b >= h - 4 or x <= 1 or r >= w - 1 or b - y < 65:
        return "UNKNOWN"
    distance = cv2.pointPolygonTest(np.float32(points) * np.float32([w, h]), ((x + r) / 2, b), True)
    return (
        "VIOLATION"
        if distance > 1e-4
        else "COMPLIANT"
        if distance < -0.008 * min(w, h)
        else "UNKNOWN"
    )


def evaluate(img, tracks, boxes, zones, p, visible=None, previous=None):
    rejected = {}
    matches = association(tracks, boxes, thresholds(p), visible, rejected)
    current = {}
    observations = {}
    workers = []
    _, width = img.shape[:2]
    zones = sorted([z for z in zones if z["enabled"]], key=lambda z: (-z["priority"], z["id"]))
    for track, (rect, score) in tracks.items():
        x, y, right, b = rect
        feet, head, torso = (visible or {}).get(track, [True, True, True])[:3]
        inside = []
        uncertain = []
        breaches = []
        for z in zones:
            state = (
                membership(rect, img.shape, z["points"])
                if score >= 0.4 and feet and calibrated(z, img.shape)
                else "UNKNOWN"
            )
            if state == "VIOLATION":
                inside.append(z)
            if state == "UNKNOWN":
                uncertain.append(z)
            if z["restricted"]:
                if state == "VIOLATION":
                    breaches.append(z["name"])
                observations[track, "Restricted entry", z["id"]] = (
                    state,
                    score,
                    {
                        **z,
                        "floor": [(x + right) / 2 / width, b / img.shape[0]]
                        if state != "UNKNOWN"
                        else None,
                    },
                )
        worker = {"track": track, "score": round(score, 3), "rect": rect, "breaches": breaches}
        worker["uncertain_zones"] = [z["name"] for z in uncertain]
        worker["zones"] = [z["name"] for z in inside]
        worker["floor"] = (
            [(x + right) / 2, b]
            if feet
            and score >= 0.4
            and x > 1
            and right < width - 1
            and b < img.shape[0] - 4
            and b - y >= 65
            else None
        )
        for kind in ["helmet", "vest"]:
            needed = [
                z
                for z in inside
                if kind in (p["required"] if z["required"] is None else z["required"])
            ]
            zone = {**needed[0], "contributors": [z["id"] for z in needed]} if needed else {}
            required = bool(needed) if inside else kind in p["required"]
            ambiguous_rule = not needed and any(
                (kind in (p["required"] if z["required"] is None else z["required"])) != required
                for z in uncertain
            )
            choices = matches.get((track, kind), {})
            state, conf = "UNKNOWN", 0
            box = None
            reason = "No reliable evidence"
            if ambiguous_rule:
                reason = "Zone uncertain"
            elif not required:
                state, reason = "EXEMPT", "Outside policy"
            elif not (head if kind == "helmet" else torso):
                reason = "Body region hidden"
            elif (
                x <= 1
                or right >= width - 1
                or (kind == "helmet" and y <= 2)
                or (kind == "vest" and b - y < 90)
            ):
                reason = "Cropped or small"
            elif len(choices) > 1:
                reason = "Conflicting evidence"
            elif (track, kind) in rejected:
                reason = rejected[track, kind]
            elif choices:
                state, (conf, box) = next(iter(choices.items()))
                reason = "Explicit missing class" if state == "VIOLATION" else "Worn region"
                if previous is not None:
                    # Suppress one frame of abrupt reassignment. Never fill missing evidence.
                    key = (track, kind)
                    cx = ((box[0] + box[2]) / 2 - x) / (right - x)
                    cy = ((box[1] + box[3]) / 2 - y) / (b - y)
                    current[key] = (state, cx, cy)
                    old, ox, oy = previous.get(key, current[key])
                    if old != state or abs(cx - ox) > 0.32 or abs(cy - oy) > 0.19:
                        state, conf, box, reason = (
                            "UNKNOWN",
                            0,
                            None,
                            "Waiting for consistent evidence",
                        )
            worker[kind] = {
                "state": state,
                "confidence": round(conf, 3),
                "reason": reason,
                "rect": box,
            }
            if state != "EXEMPT":
                observations[track, "Missing " + kind, ""] = (state, conf, zone)
        workers.append(worker)
    if previous is not None:
        previous.clear()
        previous.update(current)
    return workers, observations


def annotate(img, workers, zones, stamp):
    image = img.copy()
    h, w = img.shape[:2]
    for z in zones:
        if not z["enabled"]:
            continue
        pts = (np.array(z["points"]) * [w, h]).astype(np.int32)
        color = tuple(bytes.fromhex(z["color"][1:])[::-1])
        cv2.polylines(image, [pts], True, color, 2, cv2.LINE_AA)
        cv2.putText(image, z["name"], tuple(pts[0]), 0, 0.58, color, 2, cv2.LINE_AA)
    for worker in workers:
        x, y, r, b = [int(v) for v in worker["rect"]]
        states = [worker[k]["state"] for k in ("helmet", "vest")]
        color = (
            (83, 78, 255)
            if "VIOLATION" in states or worker["breaches"]
            else (36, 187, 249)
            if "UNKNOWN" in states or "COMPLIANT" not in states
            else (141, 210, 54)
        )
        code = {"COMPLIANT": "OK", "VIOLATION": "MISSING", "UNKNOWN": "?", "EXEMPT": "N/A"}
        label = f"#{worker['track']}  H {code[states[0]]}  V {code[states[1]]}" + (
            "  ENTRY" if worker["breaches"] else ""
        )
        cv2.rectangle(image, (x, y), (r, b), color, 2)
        if zones and worker.get("floor"):
            floor = tuple(round(a) for a in worker["floor"])
            cv2.circle(image, floor, 5, (10, 16, 23), -1, cv2.LINE_AA)
            cv2.circle(
                image,
                floor,
                3,
                (36, 187, 249) if worker["uncertain_zones"] else color,
                -1,
                cv2.LINE_AA,
            )
        for key, short in (("helmet", "H"), ("vest", "V")):
            item = worker[key]
            if item.get("rect") is None:
                continue
            a, c, d, e = (int(v) for v in item["rect"])
            item_color = (83, 78, 255) if item["state"] == "VIOLATION" else (141, 210, 54)
            cv2.rectangle(image, (a, c), (d, e), item_color, 1, cv2.LINE_AA)
            if d - a > 55 and e - c > 20:
                caption = f"{short} {item['confidence']:.0%}"
                cv2.putText(image, caption, (a + 3, e - 4), 0, 0.4, (5, 9, 16), 3, cv2.LINE_AA)
                cv2.putText(image, caption, (a + 3, e - 4), 0, 0.4, item_color, 1, cv2.LINE_AA)
        width = cv2.getTextSize(label, 0, 0.5, 1)[0][0] + 12
        left = max(0, min(x, w - width))
        top = max(y, 24)
        cv2.rectangle(image, (left, top - 24), (left + width, top), color, -1)
        cv2.putText(image, label, (left + 5, top - 7), 0, 0.5, (10, 16, 23), 1, cv2.LINE_AA)
    cv2.putText(image, stamp, (14, h - 14), 0, 0.52, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(image, stamp, (14, h - 14), 0, 0.52, (255, 255, 255), 1, cv2.LINE_AA)
    return image


class Episodes:
    def __init__(self, camera, session):
        self.camera, self.session = camera, session
        self.open = {}

        self.last_frame = None

    def tick(self, obs, frame, image, settings):
        seq, wall, now = frame[:3]
        if len(frame) > 5 and frame[5] != self.session:
            return
        if self.last_frame is not None and (seq <= self.last_frame[0] or now <= self.last_frame[1]):
            return
        self.last_frame = (seq, now)
        p = settings["policy"]
        cooldown = p.get("cooldown", 0)
        updates = []
        seen = {key[0] for key in obs}
        for key in list(self.open):
            e = self.open[key]
            state = obs.get(key, ["UNKNOWN"])[0]
            if key[0] in seen:
                e["absent"] = 0
            else:
                e["absent"] = e.get("absent", 0) + 1
            if state == "UNKNOWN" or now - e["last"] > 0.8:
                e.pop("clearing", None)
                if "id" not in e:
                    del self.open[key]
                elif now - e["last"] >= p["grace"] and not e.get("review"):
                    reason = (
                        "Track lost" if key[0] not in seen else "Visibility or policy uncertain"
                    )
                    if state != "UNKNOWN":
                        reason = "Observation gap"
                    incidents.transition(e["id"], "REVIEW_REQUIRED", reason, wall)
                    e["review"] = True
                # Drop only the in-memory handle after ByteTrack's loss buffer.
                # The persisted review stays open. Track numbers cannot be reused.
                if e.get("review") and e["absent"] > 16:
                    del self.open[key]

        for key, (state, score, zone) in obs.items():
            if state == "UNKNOWN":
                continue
            if state == "COMPLIANT":
                e = self.open.get(key)
                if not e:
                    continue
                if "id" not in e:
                    del self.open[key]
                    continue
                e["last"] = now
                if now - e.setdefault("clearing", now) >= p["clear"]:
                    incidents.transition(e["id"], "RESOLVED", "Reliable clearance", wall)
                    del self.open[key]
                continue
            if state != "VIOLATION":
                continue
            e = self.open.setdefault(key, {"start": now, "observed": wall})
            if e.get("review"):
                if incidents.transition(e["id"], "ACTIVE", "Breach visible again", wall):
                    e.pop("review")
                else:
                    # An operator may have closed this case during a visibility gap.
                    e = self.open[key] = {"start": now, "observed": wall}
            e.update(last=now)
            e.pop("clearing", None)
            track, category, _ = key
            intrusion = category == "Restricted entry"
            elapsed = now - e["start"]
            if "id" in e:
                remind = bool(cooldown and now - e["alert"] >= cooldown)
                if remind:
                    e["alert"] = now
                updates.append((e["id"], remind))
                continue
            if not intrusion and elapsed < p["confirm"]:
                continue
            severity = max(2 if intrusion else 1, zone.get("priority", 0))
            scope = zone.get("name", "Camera policy")
            why = (
                "Floor contact inside restricted polygon"
                if intrusion
                else f"Explicit negative PPE evidence for {elapsed:.1f} s"
            )
            e["alert"] = now
            e["id"] = incidents.confirm(
                {
                    "camera": self.camera,
                    "session": self.session,
                    "track": track,
                    "category": category,
                    "zone": zone.get("id"),
                    "zone_name": scope,
                    "priority": PRIORITY[severity],
                    "confidence": round(score, 3),
                    "reason": f"Worker #{track} · {scope}. {why}.",
                    "model": MODEL,
                    "revision": settings["revision"],
                    "observed": e["observed"],
                    "confirmed": wall,
                    "frame": seq,
                    "source": settings.get("source", "webcam"),
                    "media_time": frame[6] if len(frame) > 6 else None,
                    "context": {
                        "policy": p,
                        "zones": [
                            z
                            for z in settings.get("zones", [])
                            if z["id"] in zone.get("contributors", [zone.get("id")])
                        ],
                        "duration": round(elapsed, 3),
                        "floor": zone.get("floor"),
                    },
                },
                image,
            )
        incidents.observe(updates, wall)
