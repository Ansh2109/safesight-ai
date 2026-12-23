"""Floor geometry, policy combination and isolation using controlled coordinates."""

import numpy as np
import pytest
from pydantic import ValidationError

from app import rules, safety
from app.database import migrate

P = rules.Policy().model_dump()
Z = {
    "camera": "local",
    "name": "Bay",
    "points": [(0.2, 0.2), (0.8, 0.2), (0.8, 0.8), (0.2, 0.8)],
    "revision": 0,
}
base = rules.Zone(**Z).model_dump()
actor = {"login": "test"}


def test_polygon_versions_and_invalid_geometry():
    migrate()
    for points in [
        [(0, 0), (0.8, 0), (0.2, 0), (0.8, 0.8), (0, 0.8)],
        [(0, 0), (0.5, 0.5), (1, 1)],
    ]:
        with pytest.raises(ValidationError):
            rules.Zone(**{**Z, "points": points})
    saved = rules.create(rules.Zone(**Z), actor)
    updated = rules.edit(saved["id"], rules.Zone(**{**Z, "name": "Bay B", "revision": 1}), actor)
    snapshot = rules.settings("local")
    assert snapshot["zones"] == [updated] and snapshot["revision"] == 2
    rules.archive(saved["id"], 2, actor)
    assert rules.settings("local")["zones"] == []


def test_overlap_merges_rules_and_keeps_each_restricted_entry():
    zones = [
        dict(base, id="b", required=["helmet"], priority=3),
        dict(base, id="a", required=["helmet"], priority=3),
        dict(base, id="c", required=["vest"], restricted=False),
        dict(base, id="off", enabled=False),
    ]
    person, obs = safety.evaluate(
        np.zeros((400, 600, 3)),
        {5: ([230, 10, 370, 280], 0.94)},
        [[265, 25, 335, 60, 0.86, 7], [240, 90, 355, 165, 0.84, 12]],
        zones,
        {**P, "required": []},
    )
    assert len(obs) == 4 and person[0]["floor"] == [300, 280]
    assert obs[5, "Missing helmet", ""][0] == "VIOLATION"
    assert obs[5, "Missing helmet", ""][2]["id"] == "a"
    assert obs[5, "Missing helmet", ""][2]["contributors"] == ["a", "b"]
    assert (
        obs[5, "Missing vest", ""][0] == "COMPLIANT" and obs[5, "Missing vest", ""][2]["id"] == "c"
    )
    assert {k[2] for k in obs if k[1] == "Restricted entry"} == {"a", "b"}


@pytest.mark.parametrize("shape", [(720, 1280), (1080, 1920), (360, 640)])
def test_resize_edge_and_exit_margin(shape):
    h, w = shape
    z = dict(base, id="z", aspect=16 / 9)
    assert safety.calibrated(z, shape) and not safety.calibrated(z, (480, 640))
    for end, status in [
        (0.79, "VIOLATION"),
        (0.80, "UNKNOWN"),
        (0.806, "UNKNOWN"),
        (0.82, "COMPLIANT"),
    ]:
        assert safety.membership([0.4 * w, 0.1 * h, 0.6 * w, end * h], shape, z["points"]) == status


def test_uncertain_membership_only_affects_relevant_items():
    people, obs = safety.evaluate(
        np.zeros((400, 600, 3)),
        {1: ([200, 10, 400, 300], 0.9)},
        [[260, 20, 340, 65, 0.92, 3]],
        [dict(base, id="z", required=["helmet"])],
        P,
        {1: [False, True, True]},
    )
    assert people[0]["uncertain_zones"] == ["Bay"] and people[0]["floor"] is None
    assert obs[1, "Restricted entry", "z"][0] == "UNKNOWN"
    assert people[0]["helmet"]["state"] == "COMPLIANT"
    assert people[0]["vest"]["reason"] == "Zone uncertain"
