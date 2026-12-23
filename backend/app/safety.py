"""Region attribution, policy merge and elapsed-time episode transitions."""

import cv2
import numpy as np

from . import incidents
from .inference import MODEL

PRIORITY = ["Low", "Medium", "High", "Critical"]
ITEMS = {
    3: ("helmet", "COMPLIANT"),
    7: ("helmet", "VIOLATION"),
    12: ("vest", "COMPLIANT"),
    9: ("vest", "VIOLATION"),
}


# Selected on the development split. Keep existing cameras on their manual setting.
def thresholds(policy):
    if policy.get("profile") == "sensitive":
        return {3: 0.45, 7: 0.35, 12: 0.25, 9: 0.30}
    return {key: policy["confidence"] for key in ITEMS}


def association(tracks, boxes, threshold):
    matches = {}
    for x1, y1, x2, y2, score, k, *_ in boxes:
        if k not in ITEMS or score < (threshold[k] if isinstance(threshold, dict) else threshold):
            continue
        kind, state = ITEMS[k]
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        candidates = []
        for track, (rect, conf) in tracks.items():
            a, b, c, d = rect
            w, h = c - a, d - b
            if w < 20 or h < 65 or conf < 0.35:
                continue
            rx, ry = (cx - a) / w, (cy - b) / h
            if not 0.06 < rx < 0.94:
                continue
            if kind == "helmet":
                if not -0.04 < ry < 0.29 or (y2 - y1) > 0.49 * h or (x2 - x1) > 1.05 * w:
                    continue
                expected = 0.1
            else:
                if not 0.18 < ry < 0.72 or y2 - y1 < 0.12 * h:
                    continue
                expected = 0.4
            area = max(0, min(x2, c) - max(x1, a)) * max(0, min(y2, d) - max(y1, b))
            ratio = area / max(1, (x2 - x1) * (y2 - y1))
            if ratio > 0.58:
                candidates.append((abs(rx - 0.5) * 0.5 + abs(ry - expected) + 1 - ratio, track))
        candidates.sort()
        if not candidates or (len(candidates) > 1 and candidates[1][0] - candidates[0][0] < 0.16):
            continue
        key = (candidates[0][1], kind)
        evidence = matches.setdefault(key, {})
        if state not in evidence or score > evidence[state][0]:
            evidence[state] = (float(score), [float(v) for v in (x1, y1, x2, y2)])
    return matches


def membership(rect, shape, points):
    h, w = shape[:2]
    x, y, r, b = rect
    if b >= h - 4 or x <= 1 or r >= w - 1 or b - y < 65:
        return "UNKNOWN"
    distance = cv2.pointPolygonTest(np.float32(points) * np.float32([w, h]), ((x + r) / 2, b), True)
    return (
        "VIOLATION" if distance > 0 else "COMPLIANT" if distance < -0.008 * min(w, h) else "UNKNOWN"
    )


def evaluate(img, tracks, boxes, zones, p, visible=None):
    matches = association(tracks, boxes, thresholds(p))
    observations = {}
    workers = []
    _h, _w = img.shape[:2]
    zones = sorted([z for z in zones if z["enabled"]], key=lambda z: (-z["priority"], z["id"]))
    for track, (rect, score) in tracks.items():
        _x, y, _r, b = rect
        feet, head, torso = (visible or {}).get(track, [True, True, True])
        inside = []
        uncertain = False
        breaches = []
        for z in zones:
            state = membership(rect, img.shape, z["points"]) if score >= 0.4 and feet else "UNKNOWN"
            if state == "VIOLATION":
                inside.append(z)
            if state == "UNKNOWN" and z["required"] is not None:
                uncertain = True
            if z["restricted"]:
                if state == "VIOLATION":
                    breaches.append(z["name"])
                observations[track, "Restricted entry", z["id"]] = (state, score, z)
        worker = {"track": track, "score": round(score, 3), "rect": rect, "breaches": breaches}
        for kind in ["helmet", "vest"]:
            needed = [
                z
                for z in inside
                if kind in (p["required"] if z["required"] is None else z["required"])
            ]
            zone = needed[0] if needed else {}
            required = bool(needed) if inside else kind in p["required"]
            choices = matches.get((track, kind), {})
            state, conf = "UNKNOWN", 0
            box = None
            reason = "No reliable evidence"
            if uncertain:
                reason = "Zone uncertain"
            elif not required:
                state, reason = "EXEMPT", "Outside policy"
            elif not (head if kind == "helmet" else torso):
                reason = "Body region hidden"
            elif (kind == "helmet" and y <= 2) or (kind == "vest" and b - y < 90):
                reason = "Cropped or small"
            elif len(choices) > 1:
                reason = "Conflicting evidence"
            elif choices:
                state, (conf, box) = next(iter(choices.items()))
                reason = "Explicit missing class" if state == "VIOLATION" else "Worn region"
            worker[kind] = {
                "state": state,
                "confidence": round(conf, 3),
                "reason": reason,
                "rect": box,
            }
            if state != "EXEMPT":
                observations[track, "Missing " + kind, ""] = (state, conf, zone)
        workers.append(worker)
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

    def tick(self, obs, frame, image, settings):
        seq, wall, now = frame[:3]
        p = settings["policy"]
        for key in list(self.open):
            e = self.open[key]
            state = obs.get(key, ["UNKNOWN"])[0]
            if state == "UNKNOWN" or now - e["last"] > 0.8:
                e.pop("clearing", None)
                if "id" not in e:
                    del self.open[key]
                elif now - e["last"] >= p["grace"]:
                    incidents.transition(e["id"], "REVIEW_REQUIRED")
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
                    incidents.transition(e["id"], "RESOLVED")
                    del self.open[key]
                continue
            e = self.open.setdefault(key, {"start": now, "observed": wall})
            e.update(last=now)
            e.pop("clearing", None)
            track, category, _ = key
            intrusion = category == "Restricted entry"
            elapsed = now - e["start"]
            if "id" in e or (not intrusion and elapsed < p["confirm"]):
                continue
            severity = max(2 if intrusion else 1, zone.get("priority", 0))
            scope = zone.get("name", "Camera policy")
            why = (
                "Floor contact inside restricted polygon"
                if intrusion
                else f"Explicit negative PPE evidence for {elapsed:.1f} s"
            )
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
                },
                image,
            )
