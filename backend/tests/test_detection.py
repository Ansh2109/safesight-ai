"""Small deterministic fixtures for math, verification, uncertainty and provider fallback."""

from types import SimpleNamespace

import numpy as np
import pytest

from app import inference, safety
from app.rules import Policy


def test_bad_weights_stop_before_runtime(tmp_path):
    file = tmp_path / "invalid.onnx"
    with pytest.raises(FileNotFoundError):
        inference.verify(file, inference.SHA, 17, inference.CLASSES)
    file.write_bytes(b"invalid graph")
    with pytest.raises(ValueError, match="digest"):
        inference.verify(file, inference.SHA, 17, inference.CLASSES)


@pytest.mark.parametrize("shape", [(720, 1280), (1280, 720), (640, 640)])
def test_letterbox_rgb_and_class_aware_boxes(shape):
    h, w = shape
    image = np.zeros((h, w, 3), np.uint8)
    image[:, :, 2] = 255
    blob, transform = inference.prepare(image)
    assert blob.shape == (1, 3, 640, 640)
    assert blob[0, :, 320, 320].tolist() == [1, 0, 0]
    x, y, s, _, _ = transform
    raw = np.zeros((1, 6, 3), np.float32)
    raw[0, :4, :] = np.float32([[x + 100 * s], [y + 150 * s], [100 * s], [100 * s]])
    raw[0, 4, 0] = 0.9
    raw[0, 4, 1] = 0.85
    raw[0, 5, 2] = 0.8
    boxes = inference.decode(raw, transform, {0: 3, 1: 7})
    assert boxes.shape == (2, 6)
    assert set(boxes[:, 5]) == {3, 7}
    np.testing.assert_allclose(boxes[:, :4], [[50, 100, 150, 200]] * 2, atol=0.01)


def test_visibility_conflict_and_exact_pixel_box():
    frame = np.zeros((360, 480, 3), np.uint8)
    tracks = {1: ([100, 20, 250, 320], 0.81)}
    negative = [140, 30, 210, 78, 0.38, 7]
    positive = [140, 30, 210, 78, 0.87, 3]
    policy = Policy(profile="sensitive").model_dump()

    def helmet(boxes, policy=policy, visible=True):
        result, _ = safety.evaluate(frame, tracks, boxes, [], policy, {1: [True, visible, True]})
        return result[0]["helmet"]

    assert helmet([negative], Policy().model_dump())["state"] == "UNKNOWN"
    matched = helmet([negative])
    assert matched["state"] == "VIOLATION" and matched["rect"] == negative[:4]
    for item in [helmet([]), helmet([negative, positive]), helmet([positive], visible=False)]:
        assert item["state"] == "UNKNOWN" and item["rect"] is None
    workers, _ = safety.evaluate(frame, tracks, [positive], [], policy)
    annotated = safety.annotate(frame, workers, [], "test")
    assert annotated[30, 150].any() and not frame.any()


def test_gpu_failure_retries_on_cpu_once(monkeypatch):
    # Inject a failed runtime. No device, model predictions or live metrics are used.
    calls = []

    def open_test(data, gpu, profile):
        calls.append(gpu)
        if gpu:
            raise RuntimeError("CUDA unavailable")
        return ("cpu",)

    monkeypatch.setattr(inference, "open_sessions", open_test)
    instance = inference.Detector()
    instance._start((), True, False, SimpleNamespace())
    assert calls == [True, False]
    assert instance.status["device"] == "CPU" and "fallback" in instance.status["warning"]
    instance.load()
    assert len(calls) == 2


def test_runtime_loss_reloads_all_models(monkeypatch):
    calls = []

    def failed(sessions, blob):
        calls.append(sessions)
        raise RuntimeError("Execution unavailable")

    monkeypatch.setattr(inference, "load_artifacts", lambda: ())
    monkeypatch.setattr(inference, "open_sessions", lambda data, gpu, profile: ("cpu",))
    instance = inference.Detector()
    instance.sessions = ("cuda",)
    instance.status["provider"] = "CUDA"
    monkeypatch.setattr(instance, "_run", failed)
    with pytest.raises(RuntimeError, match="Execution unavailable"):
        instance.predict(np.zeros((120, 160, 3), np.uint8))
    assert calls == [("cuda",), ("cpu",)]
    assert instance.status["device"] == "CPU"


def test_combined_hats_only_add_independent_strong_boxes():
    import numpy as np

    from app.inference import shared_ppe
    from app.safety import thresholds

    vest = np.zeros((1, 17, 1), np.float32)
    vest[0, :4, 0] = [80, 80, 60, 50]
    vest[0, 7, 0] = 0.6
    hardhat = np.zeros((1, 9, 3), np.float32)
    for i, x in enumerate([81, 240, 380]):
        hardhat[0, :4, i] = [x, 80, 60, 50]
        hardhat[0, 4, i] = 0.85 if i < 2 else 0.55
    combined = shared_ppe(vest, hardhat, (0, 0, 1, 640, 640))
    assert len(combined) == 2
    assert sorted(combined[:, 0]) == [50, 210]
    assert thresholds({"profile": "balanced"})[7] == 0.25
