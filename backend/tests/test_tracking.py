"""Controlled geometry tests. The tracker itself is the installed ByteTrack."""

import numpy as np

from app import inference, safety
from app.rules import Policy

image = np.zeros((400, 600, 3), np.uint8)
policy = Policy().model_dump()


def test_two_workers_motion_occlusion_and_reset():
    first, other = inference.Tracker(), inference.Tracker()

    def update(tracker, left, right):
        boxes = []
        for x in (left, right):
            if x is not None:
                boxes.append([x, 50, x + 110, 350, 0.95, 11, 1, 1, 1])
        return tracker.update(np.float32(boxes).reshape(-1, 9), image)

    a, b = update(first, 40, 430)
    assert list(update(other, 40, None)) == [a]
    for i in range(1, 9):
        tracks = update(first, 40 + i * 7, 430 - i * 6)
        assert tracks[a][0][0] == 40 + i * 7 and tracks[b][0][0] == 430 - i * 6
    assert list(update(first, None, 376)) == [b]
    assert set(update(first, 110, 370)) == {a, b}
    assert update(first, None, None) == {} and not first.visible
    first.reset()
    assert min(update(first, 110, 370)) > max(a, b)
    assert list(update(other, 45, None)) == [a]


def test_pose_coordinates_and_padding():
    _, transform = inference.prepare(image)
    x, y, s, *_ = transform
    raw = np.zeros((1, 56, 1), np.float32)
    raw[0, :5, 0] = [x + 160 * s, y + 200 * s, 120 * s, 300 * s, 0.88]
    raw[0, 5:8, 0] = [x + 160 * s, y + 90 * s, 0.91]
    raw[0, -3:, 0] = [x + 160 * s, 10, 0.91]
    row = inference.people(raw, transform)[0]
    assert list(row[6:9]) == [0, 1, 0]
    np.testing.assert_allclose(row[9:11], [160, 90], atol=0.001)


def test_held_helmet_out_of_frame_and_changed_evidence():
    points = np.zeros((17, 3))
    points[0] = [180, 84, 0.88]
    points[5:7] = [[150, 120, 0.9], [210, 120, 0.9]]
    points[9] = [206, 65, 0.81]
    worn = [150, 44, 210, 89, 0.86, 3]
    absent = [*worn[:-1], 7]
    vest = [130, 117, 230, 207, 0.78, 12]
    previous = {}

    def evaluate(items, x=100):
        workers, _ = safety.evaluate(
            image,
            {1: ([x, 40, 260, 360], 0.94)},
            items,
            [],
            policy,
            {1: [1, 1, 1, *points.ravel()]},
            previous,
        )
        return workers[0]

    worker = evaluate([worn, vest])
    assert worker["helmet"]["reason"] == "Hand near helmet"
    assert worker["vest"]["state"] == "COMPLIANT"
    points[9] = [206, 238, 0.9]
    assert evaluate([worn])["helmet"]["state"] == "COMPLIANT"
    assert evaluate([absent])["helmet"]["state"] == "UNKNOWN"
    assert evaluate([absent])["helmet"]["state"] == "VIOLATION"
    assert evaluate([])["helmet"]["state"] == "UNKNOWN"
    assert not previous
    assert evaluate([worn], 0)["helmet"]["state"] == "UNKNOWN"
    assert evaluate([[105, 44, 143, 89, 0.9, 3]])["helmet"]["reason"] == "Away from head"
    assert evaluate([[150, 212, 210, 261, 0.9, 3]])["helmet"]["state"] == "UNKNOWN"
    assert evaluate([[150, 45, 210, 95, float("nan"), 3]])["helmet"]["state"] == "UNKNOWN"
