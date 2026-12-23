"""Match individual detector boxes to visible anatomy. No biometric templates."""

import numpy as np

ITEMS = {
    3: ("helmet", "COMPLIANT"),
    7: ("helmet", "VIOLATION"),
    12: ("vest", "COMPLIANT"),
    9: ("vest", "VIOLATION"),
}


# Selected on the development split. Keep existing cameras on their manual setting.
def thresholds(policy):
    if policy.get("profile") == "balanced":
        return {3: 0.30, 7: 0.25, 12: 0.20, 9: 0.20}
    if policy.get("profile") == "sensitive":
        return {3: 0.45, 7: 0.35, 12: 0.25, 9: 0.30}
    return {key: policy["confidence"] for key in ITEMS}


def pose_check(points, kind, state, rect, person):
    """A hand beside a helmet or a box away from the body cannot prove wear."""
    if len(points) <= 3:
        return None
    pose = np.asarray(points[3:]).reshape(17, 3)
    x, y, r, b = rect
    width, height = r - x, b - y
    if kind == "helmet":
        head = pose[:5]
        head = head[head[:, 2] > 0.45]
        if not len(head):
            return "Head hidden"
        hx, hy = np.median(head[:, :2], axis=0)
        if not (
            x - 0.18 * width <= hx <= r + 0.18 * width
            and y - 0.25 * height <= hy <= b + 1.3 * height
        ):
            return "Away from head"
        if state == "COMPLIANT" and any(
            prob >= 0.5
            and x - 0.25 * width <= wx <= r + 0.25 * width
            and y - 0.25 * height <= wy <= b + 0.25 * height
            for wx, wy, prob in pose[9:11]
        ):
            return "Hand near helmet"
    else:
        if min(pose[5:7, 2]) <= 0.4:
            return "Shoulders hidden"
        sx, sy = pose[5:7, :2].mean(axis=0)
        hips = pose[11:13]
        hips = hips[hips[:, 2] > 0.4]
        bottom = hips[:, 1].mean() if len(hips) else sy + 0.32 * (person[3] - person[1])
        if (
            not x - 0.15 * width <= sx <= r + 0.15 * width
            or b < sy + 0.08 * (person[3] - person[1])
            or y > bottom
            or bottom <= sy
        ):
            return "Away from torso"
    return None


def association(tracks, boxes, threshold, visible=None, rejected=None):
    matches = {}
    if rejected is None:
        rejected = {}
    for x1, y1, x2, y2, score, k, *_ in boxes:
        if not np.isfinite([x1, y1, x2, y2, score]).all() or x1 >= x2 or y1 >= y2 or score > 1:
            continue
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
        if not candidates:
            continue
        if len(candidates) > 1 and candidates[1][0] - candidates[0][0] < 0.16:
            for distance, number in candidates:
                if distance - candidates[0][0] < 0.16:
                    rejected[number, kind] = "Workers overlap"
            continue
        track = candidates[0][1]
        reason = pose_check(
            (visible or {}).get(track, []), kind, state, (x1, y1, x2, y2), tracks[track][0]
        )
        if reason:
            rejected[track, kind] = reason
            continue
        key = (track, kind)
        evidence = matches.setdefault(key, {})
        if state not in evidence or score > evidence[state][0]:
            evidence[state] = (float(score), [float(v) for v in (x1, y1, x2, y2)])
    return matches
