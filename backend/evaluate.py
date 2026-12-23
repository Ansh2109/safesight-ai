"""Opt-in separate evaluation on the Ultralytics Construction-PPE validation split.
No images, detections, incidents or user data are written to the application.
"""

import argparse
import json
from collections import Counter
from zipfile import ZipFile

import cv2
import numpy as np

from app.database import ROOT
from app.inference import CLASSES, detector
from app.rules import Policy
from app.safety import evaluate, thresholds

mapping = {0: 3, 2: 12, 5: 11, 6: 7, 11: 9}


def iou(a, b):
    inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return inter / max(1, (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def run(split="val", stride=1, profile="manual"):
    policy = Policy(profile=profile).model_dump()
    minimum = {11: 0.4, **thresholds(policy)}
    print("Confidence settings", minimum)
    detector.load()
    print(detector.status)
    gt, found, correct, states = Counter(), Counter(), Counter(), Counter()
    times = []
    cutoffs = (0.20, 0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60)
    sweep = Counter()
    hits = Counter()
    samples = {}
    with ZipFile(ROOT / ".cache/construction-ppe.zip") as z:
        paths = [
            p
            for p in sorted(z.namelist())
            if f"/images/{split}/" in p and p.lower().endswith((".jpg", ".png", ".jpeg"))
        ]
        for path in paths[::stride]:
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
            dets, ms = detector.predict(image, profile)
            times.append(ms)
            tracks = {}
            visible = {}
            for box in sorted(dets, key=lambda b: -b[4]):
                k = int(box[5])
                match = max(
                    ((iou(box, rect), j) for j, (kind, rect) in enumerate(truth) if k == kind),
                    default=(0, -1),
                )
                matched = match[0] >= 0.5
                if matched:
                    truth.pop(match[1])
                for cutoff in cutoffs:
                    if box[4] >= cutoff:
                        sweep[k, cutoff] += 1
                        hits[k, cutoff] += int(matched)
                if box[4] < minimum[k]:
                    continue
                if matched and k not in samples:
                    samples[k] = {
                        "source": path,
                        "size": [w, h],
                        "xyxy": np.round(box[:4].astype(float), 2).tolist(),
                        "score": round(float(box[4]), 4),
                    }
                found[k] += 1
                correct[k] += int(matched)
                if k == 11:
                    tracks[len(tracks) + 1] = (box[:4].tolist(), float(box[4]))
                    visible[len(tracks)] = box[6:].tolist()
            workers, _ = evaluate(image, tracks, dets, [], policy, visible)
            for person in workers:
                for item in ["helmet", "vest"]:
                    states[item, person[item]["state"]] += 1
    if not times:
        raise ValueError("No labelled images found")
    print(len(times), split, "images, p50 and p95 ms:", np.percentile(times, [50, 95]))
    for k, name in CLASSES.items():
        print(name, "labels", gt[k], "predictions", found[k], "matched", correct[k])
        print(
            "threshold: matched/predictions",
            " ".join(f"{cutoff:.2f}: {hits[k, cutoff]}/{sweep[k, cutoff]}" for cutoff in cutoffs),
        )
    print("Region-assigned outputs (unscored):", states)
    reports = {}
    for variant in ["balanced"] if profile == "balanced" else ["manual", "sensitive"]:
        thresholds_used = {11: 0.4, **thresholds(Policy(profile=variant).model_dump())}
        reports[variant] = {}
        for k, name in CLASSES.items():
            threshold = thresholds_used[k]
            matched = hits[k, threshold]
            predicted = sweep[k, threshold]
            reports[variant][name] = {
                "threshold": threshold,
                "labels": gt[k],
                "predicted": predicted,
                "matched": matched,
                "f1": round(2 * matched / (predicted + gt[k]), 4) if predicted + gt[k] else None,
                "precision": round(matched / predicted, 4) if predicted else None,
                "recall": round(matched / gt[k], 4) if gt[k] else None,
            }
    report = {
        "split": split,
        "stride": stride,
        "images": len(times),
        "device": detector.status,
        "ms_p50_p95": np.percentile(times, [50, 95]).tolist(),
        "comparison": reports,
        "sample_profile": profile,
        "matched_examples": samples,
    }
    report_path = ROOT / ".cache" / f"ppe-{split}-{profile}.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("Comparison report", report_path)
    if split == "val" and stride == 1 and len(samples) != len(CLASSES):
        raise RuntimeError("The validation run did not match all five required classes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["train", "val"], default="val")
    parser.add_argument("--profile", choices=["manual", "sensitive", "balanced"], default="manual")
    parser.add_argument("--stride", type=int, choices=range(1, 11), default=1)
    run(**vars(parser.parse_args()))
