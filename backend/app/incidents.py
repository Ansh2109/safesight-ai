"""Durable change cursor, evidence and human review. UTC epoch seconds."""

import asyncio
import logging
import os
import time
from datetime import UTC, datetime
from typing import Literal

import cv2
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import auth
from .database import MEDIA, audit, first, rows, tx, uid

router = APIRouter()


def emit(q, id, action):
    q(
        "INSERT INTO events(incident,action,created) VALUES(:id,:a,:t)",
        id=id,
        a=action,
        t=time.time(),
    )


def confirm(data, image):
    id = uid()
    name = (
        datetime.fromtimestamp(data["confirmed"], UTC).strftime("%Y%m%dT%H%M%S.%fZ-") + id + ".jpg"
    )
    filename = MEDIA / name
    try:
        ok, jpg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 91])
        if not ok:
            raise OSError()
        temp = filename.with_suffix(".part")
        with temp.open("xb") as output:
            output.write(jpg.tobytes())
            output.flush()
            os.fsync(output.fileno())
        temp.replace(filename)
    except (OSError, cv2.error):
        logging.getLogger(__name__).exception("Evidence write failed")
        name = None
    try:
        with tx() as q:
            q(
                """INSERT INTO incidents(id,camera,session,track,category,zone,zone_name,priority,confidence,reason,
                model,revision,observed,confirmed,frame,state,changed,evidence)
                VALUES(:id,:camera,:session,:track,:category,:zone,:zone_name,:priority,:confidence,:reason,
                :model,:revision,:observed,:confirmed,:frame,'ACTIVE',:confirmed,:evidence)""",
                **data,
                id=id,
                evidence=name,
            )
            emit(q, id, "confirmed")
    except Exception:
        if name:
            filename.unlink(missing_ok=True)
        raise
    return id


def transition(id, state):
    with tx() as q:
        if q(
            """UPDATE incidents SET state=:s,changed=:now,version=version+1 WHERE id=:id AND state='ACTIVE'""",
            s=state,
            now=time.time(),
            id=id,
        ).rowcount:
            emit(q, id, state)


def interrupt(session=None):
    for case in rows(
        "SELECT id FROM incidents WHERE state='ACTIVE' AND (:s IS NULL OR session=:s)", s=session
    ):
        transition(case["id"], "REVIEW_REQUIRED")


def public(row):
    row["evidence"] = (
        "Available" if row["evidence"] and (MEDIA / row["evidence"]).is_file() else "Unavailable"
    )
    return row


@router.get("/incidents")
def history(
    camera: str = "",
    category: str = "",
    state: str = "",
    priority: str = "",
    zone: str = "",
    since: float = 0,
    until: float = 1e12,
    search: str = "",
    pending: bool = False,
    offset: int = Query(0, ge=0),
    limit: int = Query(40, ge=1, le=200),
    u=Depends(auth.operator),
):
    result = rows(
        """SELECT i.*,c.name AS camera_name FROM incidents i JOIN cameras c ON i.camera=c.id
      WHERE (:c='' OR camera=:c) AND (:k='' OR category=:k) AND (:s='' OR state=:s)
      AND (:p='' OR priority=:p) AND (:z='' OR zone=:z) AND (:pending=0 OR disposition IS NULL)
      AND confirmed>=:a AND confirmed<:b AND (i.id LIKE :term OR reason LIKE :term OR c.name LIKE :term)
      ORDER BY confirmed DESC LIMIT :n OFFSET :offset""",
        c=camera,
        k=category,
        s=state,
        p=priority,
        z=zone,
        pending=pending,
        a=since,
        b=until,
        term="%" + search + "%",
        n=limit,
        offset=offset,
    )
    return [public(r) for r in result]


def case(id):
    row = first(
        "SELECT i.*,c.name AS camera_name FROM incidents i JOIN cameras c ON c.id=i.camera WHERE i.id=:id",
        id=id,
    )
    if not row:
        raise HTTPException(404, "Incident not found.")
    return row


@router.get("/incidents/{id}")
def detail(id: str, u=Depends(auth.operator)):
    return {
        **public(case(id)),
        "reviews": rows("SELECT * FROM incident_reviews WHERE incident=:id ORDER BY id", id=id),
        "history": rows("SELECT * FROM events WHERE incident=:id ORDER BY seq", id=id),
    }


@router.get("/incidents/{id}/evidence")
def photo(id: str, u=Depends(auth.operator)):
    name = case(id)["evidence"]
    if not name or (MEDIA / name).resolve().parent != MEDIA or not (MEDIA / name).is_file():
        raise HTTPException(404, "Snapshot unavailable.")
    with tx() as q:
        audit(q, u["login"], "evidence.read", id)
    return FileResponse(MEDIA / name, media_type="image/jpeg")


class Review(BaseModel):
    version: int
    decision: Literal[
        "Confirmed", "False positive", "Duplicate", "Association error", "Note", "Close"
    ]
    notes: str = Field(max_length=1000, default="")


@router.post("/incidents/{id}/acknowledge")
def ack(id: str, u=Depends(auth.operator)):
    with tx() as q:
        if q(
            "UPDATE incidents SET ack=:u,version=version+1 WHERE id=:id AND ack IS NULL",
            id=id,
            u=u["login"],
        ).rowcount:
            audit(q, u["login"], "acknowledge", id)
            emit(q, id, "acknowledged")
    return detail(id, u)


@router.post("/incidents/{id}/reviews")
def review(id: str, body: Review, u=Depends(auth.operator)):
    if body.decision != "Confirmed" and not body.notes.strip():
        raise HTTPException(422, "Add a reason for this decision.")
    with tx() as q:
        changed = q(
            """UPDATE incidents SET disposition=CASE WHEN :d IN ('Close','Note') THEN disposition ELSE :d END,
           state=CASE WHEN :d='Close' THEN 'CLOSED' ELSE state END,
           changed=CASE WHEN :d='Close' THEN :t ELSE changed END,version=version+1
           WHERE id=:id AND version=:v AND (:d!='Close' OR state='REVIEW_REQUIRED')""",
            id=id,
            d=body.decision,
            t=time.time(),
            v=body.version,
        )
        if not changed.rowcount:
            raise HTTPException(409, "Case changed. Refresh before reviewing.")
        q(
            "INSERT INTO incident_reviews(incident,actor,decision,notes,created) VALUES(:id,:u,:d,:n,:t)",
            id=id,
            u=u["login"],
            d=body.decision,
            n=body.notes,
            t=time.time(),
        )
        audit(q, u["login"], "review." + body.decision, id)
        emit(q, id, "reviewed")
    return detail(id, u)


def changes(after):
    return rows(
        """SELECT seq,incident,action,created,i.camera,i.category,i.track,i.zone_name,i.priority,i.confirmed
        FROM events JOIN incidents i ON incident=i.id WHERE seq>:n ORDER BY seq LIMIT 100""",
        n=after,
    )


def cursor():
    return first("SELECT COALESCE(MAX(seq),0) AS seq FROM events")["seq"]


@router.get("/events")
def events(after: int = 0, u=Depends(auth.current)):
    return {"cursor": cursor(), "items": changes(after)}


@router.websocket("/ws/events")
async def socket(ws: WebSocket, after: int = -1):
    from .main import ORIGINS

    token = ws.cookies.get("ss", "")
    if ws.headers.get("origin") not in ORIGINS or not await asyncio.to_thread(auth.session, token):
        return await ws.close(code=1008)
    await ws.accept()
    if after < 0:
        after = await asyncio.to_thread(cursor)
    await ws.send_json({"cursor": after})
    try:
        while True:
            if not await asyncio.to_thread(auth.session, token):
                return await ws.close(code=1008)
            for change in await asyncio.to_thread(changes, after):
                await ws.send_json(change)
                after = change["seq"]
            try:
                packet = await asyncio.wait_for(ws.receive(), timeout=0.15)
                if packet["type"] == "websocket.disconnect":
                    return
                await ws.close(code=1008)
                return
            except TimeoutError:
                pass
    except (WebSocketDisconnect, RuntimeError):
        return
