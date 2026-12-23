"""Opt-in separate evaluation on the Ultralytics Construction-PPE validation split.
No images, detections, incidents or user data are written to the application.
"""

from collections import Counter
from zipfile import ZipFile

import cv2
import numpy as np

from app.database import ROOT
from app.inference import CLASSES, detector
from app.rules import Policy
from app.safety import evaluate

mapping = {0: 3, 2: 12, 5: 11, 6: 7, 11: 9}


def iou(a, b):
    inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return inter / max(1, (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def main():
    detector.load()
    print(detector.status)
    gt, found, correct, states = Counter(), Counter(), Counter(), Counter()
    times = []
    with ZipFile(ROOT / ".cache/construction-ppe.zip") as z:
        print(z.read("construction-ppe/README.md")[:300])
        for path in sorted(z.namelist()):
            if "/images/val/" not in path or not path.lower().endswith((".jpg", ".png", ".jpeg")):
                continue
            image = cv2.imdecode(np.frombuffer(z.read(path), np.uint8), 1)
            h, w = image.shape[:2]
            truth = []
            for line in z.read(
                path.replace("/images/", "/labels/").rsplit(".", 1)[0] + ".txt"
            ).splitlines():
                cls, x, y, b, d = map(float, line.split())
                if cls in mapping:
                    gt[mapping[cls]] += 1
                    truth.append(
                        (
                            mapping[cls],
                            [(x - b / 2) * w, (y - d / 2) * h, (x + b / 2) * w, (y + d / 2) * h],
                        )
                    )
            dets, ms = detector.predict(image)
            times.append(ms)
            tracks = {}
            visible = {}
            for box in sorted(dets, key=lambda b: -b[4]):
                k = int(box[5])
                if box[4] < (0.4 if k == 11 else 0.45):
                    continue
                found[k] += 1
                match = max(
                    ((iou(box, rect), j) for j, (kind, rect) in enumerate(truth) if k == kind),
                    default=(0, -1),
                )
                if match[0] >= 0.5:
                    truth.pop(match[1])
                    correct[k] += 1
                if k == 11:
                    tracks[len(tracks) + 1] = (box[:4].tolist(), float(box[4]))
                    visible[len(tracks)] = box[6:].tolist()
            workers, _ = evaluate(image, tracks, dets, [], Policy().model_dump(), visible)
            for person in workers:
                for item in ["helmet", "vest"]:
                    states[item, person[item]["state"]] += 1
    print(len(times), "validation images, p50 and p95 ms:", np.percentile(times, [50, 95]))
    for k, name in CLASSES.items():
        print(name, "labels", gt[k], "predictions", found[k], "matched", correct[k])
    print("Region-assigned outputs (unscored):", states)


if __name__ == "__main__":
    main()
