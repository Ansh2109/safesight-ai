"""Durable change cursor, evidence and human review. UTC epoch seconds."""

import asyncio
import json
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from pydantic import BaseModel, Field

from . import auth, evidence
from .database import MEDIA, audit, first, rows, tx, uid

router = APIRouter()


def emit(q, id, action, reason=None):
    q(
        "INSERT INTO events(incident,action,created,reason) VALUES(:id,:a,:t,:reason)",
        id=id,
        a=action,
        t=time.time(),
        reason=reason,
    )


def confirm(data, image):
    id = uid()
    params = dict(data)
    params.setdefault("source", "webcam")
    params.setdefault("media_time", None)
    context = json.dumps(params.pop("context", {}), allow_nan=False)
    # A continuous PPE breach is one worker/item episode even across overlapping
    # policies. Restricted areas each require a separate episode.
    scope = (data["zone"] or "") if data["category"] == "Restricted entry" else ""
    name, digest, size, error = evidence.capture(data["confirmed"], id, image)
    used = False
    try:
        with tx() as q:
            if not q(
                """SELECT 1 FROM monitoring_sessions WHERE id=:s AND camera=:c AND ended IS NULL""",
                s=data["session"],
                c=data["camera"],
            ).first():
                raise ValueError("Invalid or ended monitoring session")
            if (
                data["zone"]
                and not q(
                    "SELECT id FROM zones WHERE camera=:c AND id=:z",
                    c=data["camera"],
                    z=data["zone"],
                ).first()
            ):
                raise ValueError("Zone belongs to a different camera")
            inserted = q(
                """INSERT INTO incidents(id,camera,session,track,category,zone,zone_name,priority,confidence,reason,
                model,revision,observed,confirmed,frame,state,changed,evidence,last_observed,context,
                evidence_sha256,evidence_bytes,evidence_error,episode_scope,source,media_time)
                VALUES(:id,:camera,:session,:track,:category,:zone,:zone_name,:priority,:confidence,:reason,
                :model,:revision,:observed,:confirmed,:frame,'ACTIVE',:confirmed,:evidence,:confirmed,
                :context,:digest,:size,:error,:scope,:source,:media_time) ON CONFLICT DO NOTHING""",
                **params,
                id=id,
                evidence=name,
                context=context,
                digest=digest,
                size=size,
                error=error,
                scope=scope,
            )
            if not inserted.rowcount:
                return q(
                    """SELECT id FROM incidents WHERE camera=:camera AND session=:session AND track=:track
                    AND category=:category AND episode_scope=:scope AND state IN ('ACTIVE','REVIEW_REQUIRED')""",
                    **params,
                    scope=scope,
                ).scalar_one()
            emit(q, id, "confirmed", error)
        used = True
        return id
    finally:
        if name and not used:
            evidence.discard(MEDIA / name)


def transition(id, state, reason=None, at=None):
    allowed = {
        "ACTIVE": ("REVIEW_REQUIRED",),
        "REVIEW_REQUIRED": ("ACTIVE",),
        "RESOLVED": ("ACTIVE", "REVIEW_REQUIRED"),
    }
    if state not in allowed:
        raise ValueError("Unknown transition")
    with tx() as q:
        changed = q(
            """UPDATE incidents SET state=:s,changed=:now,version=version+1,
              resolved=CASE WHEN :s='RESOLVED' THEN :now ELSE resolved END
              WHERE id=:id AND state IN (:a,:b)""",
            a=allowed[state][0],
            b=allowed[state][-1],
            s=state,
            now=time.time() if at is None else at,
            id=id,
        ).rowcount
        if changed:
            emit(q, id, state, reason)
        return bool(changed)


def observe(updates, wall):
    """Batch reliable breach timestamps. Acknowledgement suppresses reminders."""
    if not updates:
        return
    with tx() as q:
        for id, remind in updates:
            if (
                q(
                    "UPDATE incidents SET last_observed=:at WHERE id=:id AND state='ACTIVE'",
                    id=id,
                    at=wall,
                ).rowcount
                and remind
                and q("SELECT 1 FROM incidents WHERE id=:id AND ack IS NULL", id=id).first()
            ):
                emit(q, id, "reminder", "Still active and unacknowledged")


def interrupt(session=None, reason="Monitoring interrupted"):
    for case in rows(
        "SELECT id FROM incidents WHERE state='ACTIVE' AND (:s IS NULL OR session=:s)", s=session
    ):
        transition(case["id"], "REVIEW_REQUIRED", reason)


def public(row, verify=False):
    _, error = evidence.inspect(row, read=verify)
    row["evidence"] = "Unavailable" if error else "Available"
    row["evidence_error"] = error
    row["integrity"] = (
        "Unavailable" if error else "Verified" if verify and row["evidence_sha256"] else "Unchecked"
    )
    row.pop("evidence_sha256")
    row.pop("episode_scope")
    context = row.pop("context")
    if verify:
        row["context"] = json.loads(context or "{}")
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
    disposition: str = "",
    offset: int = Query(0, ge=0),
    limit: int = Query(40, ge=1, le=200),
    u=Depends(auth.operator),
):
    result = rows(
        """SELECT i.*,c.name AS camera_name FROM incidents i JOIN cameras c ON i.camera=c.id
      WHERE (:c='' OR camera=:c) AND (:k='' OR category=:k) AND (:s='' OR state=:s)
      AND (:p='' OR priority=:p) AND (:z='' OR zone=:z) AND (:pending=0 OR disposition IS NULL)
      AND (:decision='' OR disposition=:decision) AND confirmed>=:a AND confirmed<:b AND (i.id LIKE :term OR reason LIKE :term OR c.name LIKE :term)
      ORDER BY confirmed DESC,i.id LIMIT :n OFFSET :offset""",
        c=camera,
        k=category,
        s=state,
        p=priority,
        z=zone,
        pending=pending,
        decision=disposition,
        a=since,
        b=until,
        term="%" + search + "%",
        n=limit,
        offset=offset,
    )
    return [public(r) for r in result]


@router.get("/incidents/scopes")
def scopes(u=Depends(auth.operator)):
    return rows("""SELECT DISTINCT i.camera,c.name AS camera_name,i.zone,i.zone_name
        FROM incidents i JOIN cameras c ON c.id=i.camera ORDER BY c.name,i.zone_name""")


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
        **public(case(id), verify=True),
        "reviews": rows("SELECT * FROM incident_reviews WHERE incident=:id ORDER BY id", id=id),
        "history": rows("SELECT * FROM events WHERE incident=:id ORDER BY seq", id=id),
    }


@router.get("/incidents/{id}/evidence")
def photo(id: str, u=Depends(auth.operator)):
    data, error = evidence.inspect(case(id), read=True)
    if error:
        raise HTTPException(404, error)
    with tx() as q:
        audit(q, u["login"], "evidence.read", id)
    return Response(data, media_type="image/jpeg")


class Review(BaseModel):
    version: int
    decision: Literal[
        "Confirmed",
        "False positive",
        "Duplicate",
        "Association error",
        "Insufficient visibility",
        "Note",
        "Close",
    ]
    notes: str = Field(max_length=1000, default="")


@router.post("/incidents/{id}/acknowledge")
def ack(id: str, u=Depends(auth.operator)):
    with tx() as q:
        if q(
            "UPDATE incidents SET ack=:u,ack_at=:at,version=version+1 WHERE id=:id AND ack IS NULL",
            id=id,
            u=u["login"],
            at=time.time(),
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
        emit(q, id, "reviewed", body.decision)
    return detail(id, u)


def changes(after):
    return rows(
        """SELECT e.seq,e.incident,CASE WHEN e.action='reviewed' AND e.reason='Close' THEN 'CLOSED' ELSE e.action END AS action,
         e.created,i.camera,c.name AS camera_name,i.category,i.track,i.zone_name,i.priority,i.confirmed,i.source,i.media_time
        FROM events e JOIN incidents i ON e.incident=i.id JOIN cameras c ON i.camera=c.id
        WHERE e.seq>:n ORDER BY seq LIMIT 100""",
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
    heartbeat = time.monotonic() + 5
    try:
        while True:
            if not await asyncio.to_thread(auth.session, token):
                return await ws.close(code=1008)
            if time.monotonic() >= heartbeat:
                await ws.send_json({"heartbeat": after})
                heartbeat = time.monotonic() + 5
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
