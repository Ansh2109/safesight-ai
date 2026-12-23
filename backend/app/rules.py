import json
import time
from typing import Literal

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import auth
from .database import audit, first, rows, tx, uid

router = APIRouter(dependencies=[Depends(auth.current)])
Item = Literal["helmet", "vest"]


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid")
    required: list[Item] = ["helmet", "vest"]
    confidence: float = Field(default=0.45, ge=0.2, le=0.95)
    profile: Literal["manual", "sensitive", "balanced"] = "manual"
    confirm: float = Field(default=1.5, ge=0.3, le=20)
    grace: float = Field(default=2, ge=1, le=15)
    clear: float = Field(default=1, ge=0.3, le=10)
    cooldown: int = Field(default=0, ge=0, le=3600)

    @model_validator(mode="after")
    def reminder_interval(self):
        if 0 < self.cooldown < 5:
            raise ValueError("Turn reminders off with 0 or use 5–3600 seconds.")
        return self


def intersects(a, b, c, d):
    def cross(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    for i in range(2):
        if max(a[i], b[i]) < min(c[i], d[i]) or max(c[i], d[i]) < min(a[i], b[i]):
            return False
    return cross(a, b, c) * cross(a, b, d) <= 0 and cross(c, d, a) * cross(c, d, b) <= 0


class Zone(BaseModel):
    model_config = ConfigDict(extra="forbid")
    camera: str
    name: str = Field(min_length=1, max_length=50, pattern=r"\S")
    color: str = Field(default="#f59e42", pattern="^#[a-fA-F0-9]{6}$")
    enabled: bool = True
    restricted: bool = True
    priority: int = Field(default=2, ge=0, le=3)
    required: list[Item] | None = None
    points: list[tuple[float, float]] = Field(min_length=3, max_length=32)
    aspect: float | None = Field(default=None, ge=0.1, le=10)
    revision: int

    @model_validator(mode="after")
    def validate_shape(self):
        p = self.points
        if not all(0 <= v <= 1 for point in p for v in point) or len(set(p)) != len(p):
            raise ValueError("Use distinct points inside the view.")
        edges = list(zip(p, p[1:] + p[:1]))
        for i, (a, b) in enumerate(edges):
            prev = p[i - 1]
            first_edge = (prev[0] - a[0], prev[1] - a[1])
            next_edge = (b[0] - a[0], b[1] - a[1])
            if (
                abs(first_edge[0] * next_edge[1] - first_edge[1] * next_edge[0]) < 1e-10
                and np.dot(first_edge, next_edge) > 0
            ):
                raise ValueError("Adjacent edges must not double back.")
            for j, (c, d) in enumerate(edges):
                if j > i + 1 and (i, j) != (0, len(p) - 1) and intersects(a, b, c, d):
                    raise ValueError("Polygon sides must not cross.")
        if cv2.contourArea(np.float32(p)) < 0.0005:
            raise ValueError("Draw a larger polygon.")
        return self


def camera_exists(camera):
    if not first("SELECT id FROM cameras WHERE id=:c AND archived=0", c=camera):
        raise HTTPException(404, "Camera unavailable.")


@router.get("/settings")
def settings(camera: str):
    # One SQLite statement keeps the revision, rules and polygons consistent.
    snapshot = rows(
        """SELECT r.revision,r.policy,z.id,z.data,z.revision AS saved
        FROM cameras c LEFT JOIN rules r ON r.camera=c.id AND
        r.revision=(SELECT MAX(revision) FROM rules WHERE camera=c.id)
        LEFT JOIN zones z ON z.camera=c.id AND z.archived=0
        WHERE c.id=:c AND c.archived=0 ORDER BY z.id""",
        c=camera,
    )
    if not snapshot:
        raise HTTPException(404, "Camera unavailable.")
    row = snapshot[0]
    return {
        "revision": row["revision"] or 0,
        "policy": Policy.model_validate_json(row["policy"]).model_dump()
        if row["policy"]
        else Policy(profile="balanced").model_dump(),
        "zones": [
            {**json.loads(r["data"]), "id": r["id"], "revision": r["saved"]}
            for r in snapshot
            if r["id"]
        ],
    }


@router.get("/zones")
def zones(camera: str):
    camera_exists(camera)
    return [
        {**json.loads(r["data"]), "id": r["id"], "revision": r["revision"]}
        for r in rows("SELECT * FROM zones WHERE camera=:c AND archived=0 ORDER BY id", c=camera)
    ]


@router.get("/zones/{id}")
def get_zone(id: str):
    r = first("SELECT * FROM zones WHERE id=:id AND archived=0", id=id)
    if not r:
        raise HTTPException(404, "Zone not found.")
    return {**json.loads(r["data"]), "id": r["id"], "revision": r["revision"]}


def revision(q, camera, rev, policy=None):
    last = (
        q("SELECT * FROM rules WHERE camera=:c ORDER BY revision DESC LIMIT 1", c=camera)
        .mappings()
        .first()
    )
    if rev != (last["revision"] if last else 0):
        raise HTTPException(409, "Settings changed. Reopen this editor.")
    q(
        "INSERT INTO rules VALUES(:c,:r,:p,:t)",
        c=camera,
        r=rev + 1,
        p=policy or (last["policy"] if last else Policy(profile="balanced").model_dump_json()),
        t=time.time(),
    )


@router.patch("/settings")
def update(camera: str, rev: int, body: Policy, u=Depends(auth.admin)):
    camera_exists(camera)
    with tx() as q:
        audit(q, u["login"], "policy", camera)
        revision(q, camera, rev, body.model_dump_json())
    return settings(camera)


@router.post("/zones")
def create(body: Zone, u=Depends(auth.operator)):
    return save(uid(), body, u, True)


@router.patch("/zones/{id}")
def edit(id: str, body: Zone, u=Depends(auth.operator)):
    return save(id, body, u, False)


def save(id, body, u, new):
    camera_exists(body.camera)
    with tx() as q:
        audit(q, u["login"], "zone.save", id)
        revision(q, body.camera, body.revision)
        params = {"id": id, "c": body.camera, "d": body.model_dump_json(), "r": body.revision + 1}
        if new:
            q("INSERT INTO zones(id,camera,data,revision) VALUES(:id,:c,:d,:r)", **params)
        elif not q(
            "UPDATE zones SET data=:d,revision=:r WHERE id=:id AND camera=:c AND archived=0",
            **params,
        ).rowcount:
            raise HTTPException(404, "Zone unavailable.")
    return get_zone(id)


@router.delete("/zones/{id}")
def archive(id: str, rev: int, u=Depends(auth.operator)):
    with tx() as q:
        audit(q, u["login"], "zone.archive", id)
        row = q("SELECT camera FROM zones WHERE id=:id AND archived=0", id=id).first()
        if not row:
            raise HTTPException(404, "Zone unavailable.")
        revision(q, row.camera, rev)
        q("UPDATE zones SET archived=1 WHERE id=:id", id=id)
    return {"ok": True}
