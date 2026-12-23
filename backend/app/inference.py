"""Three pinned local ONNX exports. No executable checkpoints or runtime downloads."""

import ast
import hashlib
import logging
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
    scores = raw[:, 4:].max(1)
    # Most anchors are background. Only classify plausible rows.
    keep = scores >= 0.1
    raw, scores = raw[keep], scores[keep]
    cls = raw[:, 4:].argmax(1)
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


def shared_ppe(vest, helmet, transform):
    """Use both existing hardhat outputs without a fourth network pass."""
    primary = decode(vest, transform, {3: 3, 9: 9, 12: 12})
    secondary = decode(helmet, transform, {0: 3, 1: 7})
    hats = primary[(primary[:, 5] == 3) & (primary[:, 4] >= 0.30)]
    extra = []
    for candidate in secondary[(secondary[:, 5] == 3) & (secondary[:, 4] >= 0.65)]:
        x, y, r, b = candidate[:4]
        left, top, right, bottom = hats[:, :4].T
        overlap = np.maximum(0, np.minimum(right, r) - np.maximum(left, x)) * np.maximum(
            0, np.minimum(bottom, b) - np.maximum(top, y)
        )
        area = (r - x) * (b - y) + (right - left) * (bottom - top)
        if not np.any(overlap > 0.30 * (area - overlap)):
            extra.append(candidate)
    return np.vstack(
        [
            primary,
            secondary[secondary[:, 5] == 7],
            np.asarray(extra, dtype=np.float32).reshape(-1, 6),
        ]
    )


def people(output, transform):
    x, y, s, w, h = transform
    candidates = output[0].T
    candidates = candidates[candidates[:, 4] > 0.1]
    coords = candidates[:, :4].copy()
    coords[:, :2] -= coords[:, 2:] / 2
    boxes = []
    for i in cv2.dnn.NMSBoxes(coords.tolist(), candidates[:, 4].tolist(), 0.1, 0.5, top_k=400):
        a, b, c, d = coords[i]
        points = candidates[i, 5:].reshape(17, 3).copy()
        points[:, :2] = (points[:, :2] - [x, y]) / s
        outside = ((points[:, :2] < 0) | (points[:, :2] >= [w, h])).any(axis=1)
        points[outside, 2] = 0
        if (
            not np.isfinite(points).all()
            or a + c <= x
            or b + d <= y
            or a >= x + w * s
            or b >= y + h * s
        ):
            continue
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
                *points.ravel(),
            ]
        )
    return np.array(boxes, dtype=np.float32).reshape(-1, 9 + 17 * 3)


def load_artifacts():
    """Check all files before creating even the first runtime session."""
    return (
        verify(WEIGHTS, SHA, 17, CLASSES),
        verify(WEIGHTS.with_name("yolov8n-pose.onnx"), POSE_SHA, 56, {0: "person"}),
        verify(
            WEIGHTS.with_name("nd-ppe.onnx"),
            HELMET_SHA,
            9,
            {0: "hardhat", 1: "no-hardhat", 2: "vest", 3: "no-vest", 4: "person"},
        ),
    )


def open_sessions(artifacts, gpu, profile):
    import onnxruntime as ort

    provider = "CUDAExecutionProvider" if gpu else "CPUExecutionProvider"
    sessions = []
    sample = {"images": np.zeros((1, 3, 640, 640), np.float32)}
    for component, data in zip(("vest", "pose", "helmet"), artifacts, strict=True):
        opt = ort.SessionOptions()
        # CUDA handles convolution. Avoid idle CPU pools competing with capture.
        opt.intra_op_num_threads = 1 if gpu else 4
        opt.add_session_config_entry("session.intra_op.allow_spinning", "0")
        if profile:
            opt.enable_profiling = True
            opt.profile_file_prefix = str(ROOT / ".cache" / f"ort-{component}")
        sess = ort.InferenceSession(data, sess_options=opt, providers=[provider])
        sess.disable_fallback()
        if provider not in sess.get_providers():
            raise RuntimeError(f"{component} did not load on {provider}")
        output = sess.run(None, sample)[0]
        if not np.isfinite(output).all():
            raise RuntimeError("Invalid model output")
        sessions.append(sess)
    return tuple(sessions)


class Detector:
    def __init__(self, profile=False):
        self.sessions = None
        self.status = {"model": MODEL, "device": None, "state": "Idle", "warning": ""}
        self.lock = threading.Lock()
        self.profile = profile

    def load(self):
        with self.lock:
            if self.sessions is not None:
                return
            self.status.update(state="Loading", warning="")
            try:
                data = load_artifacts()
                # Windows loads the CUDA runtime supplied by torch first.
                import torch

                force_cpu = os.getenv("SS_DEVICE", "auto") == "cpu"
                gpu = not force_cpu and torch.cuda.is_available()
                self._start(data, gpu, force_cpu, torch)
            except Exception as err:
                self.status.update(
                    state="Unavailable",
                    device=None,
                    warning="Model check failed. Verify all three ONNX files and the server log."
                    if isinstance(err, (ValueError, OSError))
                    else "Inference could not start. Check the device profile and server log.",
                )
                raise

    def _start(self, artifacts, gpu, force_cpu, torch):
        if gpu:
            try:
                sessions = open_sessions(artifacts, True, self.profile)
                name = torch.cuda.get_device_name(0)
                self.sessions = sessions
                self.status.update(device=name, provider="CUDA", warning="", state="Ready")
                return
            except Exception:
                logging.getLogger(__name__).exception(
                    "CUDA startup failed. Retrying all graphs on CPU"
                )
        self._start_cpu(artifacts, force_cpu)

    def _start_cpu(self, artifacts, explicit):
        self.sessions = open_sessions(artifacts, False, self.profile)
        self.status.update(
            device="CPU",
            provider="CPU",
            state="Ready",
            warning=""
            if explicit
            else "CUDA unavailable. CPU fallback in use. Analysis may be slower.",
        )

    @staticmethod
    def _run(sessions, blob):
        feeds = {"images": blob}
        return tuple(session.run(None, feeds)[0] for session in sessions)

    def predict(self, img, profile="manual"):
        start = time.perf_counter()
        blob, t = prepare(img)
        sessions = self.sessions
        if sessions is None:
            raise RuntimeError("Load models before calling predict")
        try:
            vest, pose, helmet = self._run(sessions, blob)
        except Exception:
            with self.lock:
                if self.sessions is sessions:
                    if self.status.get("provider") != "CUDA":
                        raise
                    logging.getLogger(__name__).exception("CUDA execution failed. Switching to CPU")
                    self._start_cpu(load_artifacts(), False)
            # The old frame may be stale. The caller checks its age again.
            vest, pose, helmet = self._run(self.sessions, blob)
        boxes = (
            shared_ppe(vest, helmet, t)
            if profile == "balanced"
            else np.vstack([decode(vest, t, {9: 9, 12: 12}), decode(helmet, t, {0: 3, 1: 7})])
        )
        persons = people(pose, t)
        boxes = np.pad(boxes, ((0, 0), (0, persons.shape[1] - 6)))
        boxes = np.vstack([boxes, persons])
        return boxes, round((time.perf_counter() - start) * 1000, 1)


class Tracker:
    def __init__(self):
        self.highest = 0
        self.reset()

    def reset(self):
        """Start a new matching window without reissuing a number in this session."""
        from ultralytics.engine.results import Boxes
        from ultralytics.trackers.byte_tracker import BYTETracker

        self.offset = self.highest
        self.visible = {}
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
        result = {}
        self.visible = {}
        for t in tracks:
            # ByteTrack provides identity. Use this frame's measurement for the
            # floor test and body landmarks, never a predicted or lagging box.
            number = self.offset + int(t[4])
            person = persons[int(t[7])]
            self.highest = max(self.highest, number)
            self.visible[number] = person[6:].tolist()
            result[number] = (person[:4].tolist(), float(person[4]))
        return result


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
    expected = (
        "CPUExecutionProvider" if os.getenv("SS_DEVICE") == "cpu" else "CUDAExecutionProvider"
    )
    for name, session in zip(("Vest", "Pose", "Helmet"), instance.sessions, strict=True):
        trace = json.loads(Path(session.end_profiling()).read_text())
        providers = {
            node["args"]["provider"] for node in trace if "provider" in node.get("args", {})
        }
        print(name, "executed providers:", providers)
        if expected not in providers:
            raise RuntimeError(f"{name} did not run on {expected}. See device status above.")
