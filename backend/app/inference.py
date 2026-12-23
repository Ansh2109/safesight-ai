"""Three pinned local ONNX exports. No executable checkpoints or runtime downloads."""

import ast
import hashlib
import os
import threading
import time
from types import SimpleNamespace

import cv2
import numpy as np

from .database import ROOT

WEIGHTS = ROOT / "ml/weights/safetyvision-v2-640.onnx"
SHA = "ea18ae903a566e8fa76f3ee1c503075522dca269269315e9c862efa170430b35"
MODEL = "SafetyVision v2 · ND PPE 11s · YOLOv8n Pose"
HELMET_SHA = "f3d600afc077aac988a25f6f51a04f80a81857fa30943fc91fb11eebc0afe1e4"
POSE_SHA = "6e9dd5921b13b9d1bc41effe46ce6e6b33ea342cd501ed7481c6ffe148958eb6"
CLASSES = {3: "Hardhat", 7: "NO-Hardhat", 9: "NO-Safety Vest", 11: "Person", 12: "Safety Vest"}


def verify(path, sha, channels, labels):
    import onnx

    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("Model digest mismatch")
    m = onnx.load_model_from_string(data)
    g = m.graph
    names = ast.literal_eval(next(v.value for v in m.metadata_props if v.key == "names"))
    shapes = [[d.dim_value for d in x.type.tensor_type.shape.dim] for x in (*g.input, *g.output)]
    if (
        shapes != [[1, 3, 640, 640], [1, channels, 8400]]
        or any(names[k] != v for k, v in labels.items())
        or any(n.domain for n in g.node)
        or m.functions
        or any(t.external_data for t in g.initializer)
        or any(x.type.tensor_type.elem_type != 1 for x in (*g.input, *g.output))
    ):
        raise ValueError("Unsupported model contract")
    onnx.checker.check_model(m)
    return data


def prepare(img):
    h, w = img.shape[:2]
    scale = 640 / max(w, h)
    width, height = round(w * scale), round(h * scale)
    x, y = (640 - width) // 2, (640 - height) // 2
    square = np.full((640, 640, 3), 114, dtype=np.uint8)
    square[y : y + height, x : x + width] = cv2.resize(img, (width, height))
    return cv2.dnn.blobFromImage(square, 1 / 255, swapRB=True), (x, y, scale, w, h)


def decode(output, transform, classes):
    x, y, s, w, h = transform
    raw = output[0].T
    cls = raw[:, 4:].argmax(1)
    scores = raw[:, 4:].max(1)
    boxes = []
    for index, k in classes.items():
        threshold = 0.1 if k == 11 else 0.15
        pick = (cls == index) & (scores >= threshold)
        coords = raw[pick, :4].copy()
        if not len(coords):
            continue
        coords[:, :2] -= coords[:, 2:] / 2
        conf = scores[pick]
        for i in cv2.dnn.NMSBoxes(coords.tolist(), conf.tolist(), threshold, 0.48, top_k=500):
            a, b, c, d = coords[i]
            rect = [
                max(0, (a - x) / s),
                max(0, (b - y) / s),
                min(w, (a + c - x) / s),
                min(h, (b + d - y) / s),
            ]
            if rect[2] > rect[0] + 3 and rect[3] > rect[1] + 3:
                boxes.append([*rect, conf[i], k])
    return np.array(boxes, dtype=np.float32).reshape(-1, 6)


def people(output, transform):
    x, y, s, w, h = transform
    candidates = output[0].T
    candidates = candidates[candidates[:, 4] > 0.1]
    coords = candidates[:, :4].copy()
    coords[:, :2] -= coords[:, 2:] / 2
    boxes = []
    for i in cv2.dnn.NMSBoxes(coords.tolist(), candidates[:, 4].tolist(), 0.1, 0.5, top_k=400):
        a, b, c, d = coords[i]
        points = candidates[i, 5:].reshape(17, 3)
        feet = points[15:17, 2].max() > 0.45
        head = points[:5, 2].max() > 0.45
        torso = points[5:7, 2].min() > 0.4
        boxes.append(
            [
                max(0, (a - x) / s),
                max(0, (b - y) / s),
                min(w, (a + c - x) / s),
                min(h, (b + d - y) / s),
                candidates[i, 4],
                11,
                feet,
                head,
                torso,
            ]
        )
    return np.array(boxes, dtype=np.float32).reshape(-1, 9)


class Detector:
    def __init__(self, profile=False):
        self.session = None
        self.status = {"model": MODEL, "device": None, "state": "Idle", "warning": ""}
        self.lock = threading.Lock()
        self.profile = profile

    def load(self):
        with self.lock:
            if self.session is not None:
                return
            self.status.update(state="Loading", warning="")
            try:
                data = verify(WEIGHTS, SHA, 17, CLASSES)
                pose_data = verify(
                    WEIGHTS.with_name("yolov8n-pose.onnx"), POSE_SHA, 56, {0: "person"}
                )
                helmet_data = verify(
                    WEIGHTS.with_name("nd-ppe.onnx"), HELMET_SHA, 9, {0: "hardhat", 1: "no-hardhat"}
                )
                # On Windows, import torch first to locate its CUDA runtime DLLs.
                import torch

                gpu = os.getenv("SS_DEVICE", "auto") != "cpu" and torch.cuda.is_available()
                import onnxruntime as ort

                opt = ort.SessionOptions()
                opt.intra_op_num_threads = 4
                opt.enable_profiling = self.profile
                if self.profile:
                    opt.profile_file_prefix = str(ROOT / ".cache/ort")
                requested = (
                    ["CUDAExecutionProvider", "CPUExecutionProvider"]
                    if gpu
                    else ["CPUExecutionProvider"]
                )
                sess = ort.InferenceSession(data, sess_options=opt, providers=requested)
                if self.profile:
                    opt.profile_file_prefix = str(ROOT / ".cache/ort-pose")
                self.pose = ort.InferenceSession(pose_data, sess_options=opt, providers=requested)
                if self.profile:
                    opt.profile_file_prefix = str(ROOT / ".cache/ort-helmet")
                self.helmet = ort.InferenceSession(
                    helmet_data, sess_options=opt, providers=requested
                )
                cuda = all(
                    "CUDAExecutionProvider" in r.get_providers()
                    for r in (sess, self.pose, self.helmet)
                )
                self.status.update(
                    device=torch.cuda.get_device_name(0) if cuda else "CPU",
                    warning=""
                    if cuda or os.getenv("SS_DEVICE") == "cpu"
                    else "CUDA unavailable. CPU fallback in use.",
                )
                sess.run(None, {"images": np.zeros((1, 3, 640, 640), np.float32)})
                self.pose.run(None, {"images": np.zeros((1, 3, 640, 640), np.float32)})
                self.helmet.run(None, {"images": np.zeros((1, 3, 640, 640), np.float32)})
                self.session = sess
                self.status.update(state="Ready")
            except Exception:
                self.status.update(
                    state="Unavailable", warning="Check model.ps1, device profile and server log."
                )
                raise

    def predict(self, img):
        start = time.perf_counter()
        blob, t = prepare(img)
        out = self.session.run(None, {"images": blob})[0]
        helmet = self.helmet.run(None, {"images": blob})[0]
        boxes = np.vstack([decode(out, t, {9: 9, 12: 12}), decode(helmet, t, {0: 3, 1: 7})])
        boxes = np.pad(boxes, ((0, 0), (0, 3)))
        boxes = np.vstack([boxes, people(self.pose.run(None, {"images": blob})[0], t)])
        return boxes, round((time.perf_counter() - start) * 1000, 1)


class Tracker:
    def __init__(self):
        from ultralytics.engine.results import Boxes
        from ultralytics.trackers.byte_tracker import BYTETracker

        self.boxes = Boxes
        self.impl = BYTETracker(
            SimpleNamespace(
                track_high_thresh=0.35,
                track_low_thresh=0.1,
                new_track_thresh=0.4,
                track_buffer=15,
                match_thresh=0.8,
                fuse_score=True,
            )
        )

    def update(self, dets, img):
        persons = dets[dets[:, 5] == 11]
        tracks = self.impl.update(self.boxes(persons[:, :6], img.shape[:2]), img)
        self.visible = {int(t[4]): persons[int(t[7]), 6:].tolist() for t in tracks}
        return {int(t[4]): ([float(x) for x in t[:4]], float(t[5])) for t in tracks}


detector = Detector()
if __name__ == "__main__":
    import json
    from pathlib import Path

    instance = Detector(True)
    instance.load()
    print(instance.status)
    tracker = Tracker()
    im = np.zeros((720, 1280, 3), np.uint8)
    for i in range(5):
        dets, ms = instance.predict(im)
        print("Blank tensor smoke test", ms, "ms", len(tracker.update(dets, im)), "tracks")
    for session in (instance.session, instance.pose, instance.helmet):
        trace = json.loads(Path(session.end_profiling()).read_text())
        print(
            "Executed providers:",
            {node["args"]["provider"] for node in trace if "provider" in node.get("args", {})},
        )
