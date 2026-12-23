"""One owner per physical camera. Readers only consume the newest complete frame."""

import asyncio
import logging
import threading
import time
from collections import deque
from typing import Literal

import cv2
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError

from . import auth, incidents, inputs
from .database import audit, first, rows, tx, uid
from .pipeline import Analysis
from .sources import paced, source_for

router = APIRouter(prefix="/cameras", dependencies=[Depends(auth.current)])
lock = threading.RLock()
owners = {}
clock = time.monotonic


def config(id):
    row = first("SELECT * FROM cameras WHERE id=:id AND archived=0", id=id)
    if not row:
        raise HTTPException(404, "Camera not found.")
    return row


class Camera(BaseModel):
    name: str = Field(min_length=1, max_length=60, pattern=r"\S")
    location: str = Field(min_length=1, max_length=80, pattern=r"\S")
    source: Literal["webcam", "rtsp", "http", "file"] = "webcam"
    input_key: str = Field(default="", max_length=80)
    enabled: bool = True
    device: int = Field(default=0, ge=0, le=15)
    width: int = Field(default=1280, ge=320, le=1920)
    height: int = Field(default=720, ge=240, le=1080)
    fps: int = Field(default=20, ge=5, le=30)
    updated: float | None = None


class Feed:
    def __init__(self, c, analyze=True):
        self.c = c
        self.id = c["id"]
        self.sid = uid()
        self.cancel = threading.Event()
        self.ready = threading.Event()
        self.analysis_frame = threading.Event()
        self.raw = self.jpeg = None
        self.times = deque(maxlen=40)
        self.state = "Starting"
        self.message = ""
        self.count = 0
        self.duplicates = 0
        self.opened = clock()
        self.started = time.time()
        self.analyze = analyze
        self.viewers = 0
        self.editors = 0
        self.retry_at = 0.0
        self.last_read = None
        self.backend = None
        self.file = c.get("source") == "file"
        self.position = self.duration = None
        self.active_source = None
        self.reconnects = 0
        self.capture = threading.Thread(target=self.grab, daemon=True)
        self.renderer = threading.Thread(target=self.render, daemon=True)
        self.analysis = Analysis(self)

    def change(self, state, message=""):
        if self.state == state and self.message == message:
            return
        self.state, self.message = state, message
        try:
            with tx() as q:
                q(
                    "INSERT INTO camera_health_logs(camera,state,reason,created) VALUES(:id,:s,:r,:t)",
                    id=self.id,
                    s=state,
                    r=message,
                    t=time.time(),
                )
        except Exception:
            logging.getLogger(__name__).exception("Camera health log unavailable")

    def grab(self):
        delay = 1
        driver = 0
        while not self.cancel.is_set():
            cap = None
            try:
                if self.file and self.analyze:
                    while not self.analysis.ready.wait(0.1):
                        if self.cancel.is_set():
                            return
                        if self.analysis.stats["state"] == "Unavailable":
                            self.finish(
                                "Failed", "Analysis unavailable. Check models or use Preview only."
                            )
                            return
                cap = source_for(self.c, driver)
                self.active_source = cap
                cap.open()
                self.backend = cap.backend
                self.duration = cap.duration
                old = None
                previous = None
                moved = clock()
                warning = ""
                for img in paced(self, cap):
                    if self.cancel.is_set():
                        break
                    if img is None or not img.size or img.ndim != 3 or img.shape[2] != 3:
                        raise OSError("Invalid image")
                    self.position = cap.position
                    now = clock()
                    self.last_read = time.time()
                    # Some Windows drivers return one exposure twice. A repeated
                    # buffer must never advance a pending PPE confirmation.
                    if not self.file:
                        if (
                            previous is not None
                            and previous.shape == img.shape
                            and cv2.norm(previous, img, cv2.NORM_INF) == 0
                        ):
                            self.duplicates += 1
                            if self.raw and now - self.raw[2] > 3:
                                self.change("Degraded", "Frozen image")
                            continue
                        previous = img
                    if old is None and self.count:
                        self.new_session()
                    if self.count % 8 == 0 or old is None:
                        gray = cv2.cvtColor(cv2.resize(img, (240, 135)), cv2.COLOR_BGR2GRAY)
                        if old is None or cv2.norm(old, gray, cv2.NORM_INF) > 0:
                            moved = now
                        old = gray
                        warning = (
                            "Frozen image"
                            if now - moved > 3
                            else "Low light"
                            if gray.mean() < 22
                            else "Overexposed"
                            if gray.mean() > 241
                            else "Low detail or blur"
                            if cv2.Laplacian(gray, cv2.CV_32F).var() < 18
                            else ""
                        )
                    self.count += 1
                    self.times.append(now)
                    self.retry_at = 0
                    self.raw = (
                        self.count,
                        self.last_read,
                        now,
                        img,
                        warning,
                        self.sid,
                        self.position,
                    )
                    self.ready.set()
                    self.analysis_frame.set()
                    self.change(
                        "Degraded" if warning else "Playback" if self.file else "Live", warning
                    )
                    delay = 1
            except EOFError:
                if self.file:
                    end = clock() + 1
                    while (
                        self.analyze
                        and self.analysis.stats.get("frame") != self.count
                        and clock() < end
                        and not self.cancel.wait(0.02)
                    ):
                        pass
                    self.finish("Ended", "End of recording")
                    return
                raise
            except (OSError, ValueError, KeyError, cv2.error):
                if self.cancel.is_set():
                    return
                self.raw = self.jpeg = None
                self.analysis_frame.set()
                self.times.clear()
                if self.file:
                    self.finish(
                        "Failed",
                        "Recording unavailable or invalid. Check FFmpeg, format and file integrity.",
                    )
                    return
                self.retry_at = clock() + delay
                self.change(
                    "Retrying",
                    "Check the authorised camera, network and stream format."
                    if self.c.get("source", "webcam") != "webcam"
                    else "Check Windows camera access, device index and other camera apps.",
                )
                driver += 1
            finally:
                if cap is not None:
                    cap.close()
                self.active_source = None
            self.cancel.wait(delay)
            delay = min(delay * 2, 15)

    def finish(self, state, message):
        if self.cancel.is_set():
            return
        self.raw = self.jpeg = None
        self.cancel.set()
        self.ready.set()
        self.analysis_frame.set()
        incidents.interrupt(self.sid, message)
        with tx() as q:
            q(
                "UPDATE monitoring_sessions SET ended=:t,reason=:reason WHERE id=:id",
                t=time.time(),
                reason=message,
                id=self.sid,
            )
        self.change(state, message)

    def new_session(self):
        previous = self.sid
        sid = uid()
        now = time.time()
        incidents.interrupt(previous, "Camera reconnected")
        with tx() as q:
            q(
                "UPDATE monitoring_sessions SET ended=:t,reason='reconnect' WHERE id=:s",
                t=now,
                s=previous,
            )
            q(
                "INSERT INTO monitoring_sessions(id,camera,started) VALUES(:s,:c,:t)",
                s=sid,
                c=self.id,
                t=now,
            )
        self.sid = sid
        self.reconnects += 1
        self.started = now
        self.count = 0

    def render(self):
        while not self.cancel.is_set():
            self.ready.wait(0.25)
            self.ready.clear()
            frame = self.raw
            if (
                frame is None
                or (not self.editors and self.analysis.latest())
                or (self.jpeg and self.jpeg[0] == frame[0])
            ):
                continue
            ok, data = cv2.imencode(".jpg", frame[3], [cv2.IMWRITE_JPEG_QUALITY, 82])
            if ok and self.raw is not None and frame[5] == self.sid:
                self.jpeg = (*frame[:3], data.tobytes(), frame[5])

    def latest(self, preview=False):
        image = self.jpeg if preview else (self.analysis.latest() or self.jpeg)
        if (
            not image
            or self.raw is None
            or image[4] != self.sid
            or self.cancel.is_set()
            or clock() - image[2] >= 2
        ):
            return None
        return image

    def status(self):
        img = self.latest()
        raw = self.raw
        times = list(self.times)
        hz = (
            round((len(times) - 1) / (times[-1] - times[0]), 1)
            if img and len(times) > 1 and times[-1] > times[0]
            else None
        )
        ended = self.state in ("Ended", "Failed")
        state = (
            self.state
            if ended
            else "Stopping"
            if self.cancel.is_set()
            else "Stale"
            if self.state in ("Live", "Playback", "Degraded") and not img
            else self.state
        )
        return {
            "state": state,
            "message": self.message,
            "session": None if ended else self.sid,
            "media_time": self.position,
            "duration": self.duration,
            "started": self.started,
            "ai": {"state": "Off"}
            if ended
            else self.analysis.status()
            if self.analyze
            else {
                "state": "Off",
                "model": "Preview only",
                "warning": "No safety checks or incident recording.",
            },
            "analyze": self.analyze,
            "viewers": self.viewers,
            "capture_backend": self.backend,
            "last_read": self.last_read,
            "retry_in": max(0, round(self.retry_at - clock()))
            if self.state == "Retrying"
            else None,
            "reconnects": self.reconnects,
            "frames": self.count,
            "duplicates": self.duplicates,
            "uptime": None if ended else round(clock() - self.opened),
            "capture_fps": hz,
            "age_ms": round(1000 * (clock() - img[2])) if img else None,
            "size": list(raw[3].shape[:2][::-1]) if raw and img else None,
        }


def info(c):
    owner = owners.get(c["id"])
    return {
        **c,
        **(owner.status() if owner else {"state": "Stopped", "session": None, "message": ""}),
    }


@router.get("")
def cameras():
    return [info(c) for c in rows("SELECT * FROM cameras WHERE archived=0 ORDER BY created")]


@router.get("/{id}")
@router.get("/{id}/health")
def detail(id: str):
    return info(config(id))


@router.post("")
def add(body: Camera, u=Depends(auth.admin)):
    return save(uid(), body, u, True)


def release_finished(id):
    if id in owners and owners[id].state in ("Failed", "Ended"):
        owners[id].capture.join(3)
        if owners[id].analysis.thread.is_alive():
            owners[id].analysis.thread.join(2)
        if owners[id].capture.is_alive() or owners[id].analysis.thread.is_alive():
            raise HTTPException(409, "Recording is closing. Retry shortly.")
        del owners[id]


def save(id, body, u, new):
    try:
        inputs.validate(body.source, body.input_key)
    except ValueError as err:
        raise HTTPException(422, str(err)) from None
    with lock:
        release_finished(id)
        if id in owners:
            raise HTTPException(409, "Stop monitoring before editing.")
        if not new:
            existing = config(id)
            if existing["source"] != body.source or existing["input_key"] != body.input_key:
                raise HTTPException(409, "Register a new source to keep its history separate.")
            if any(
                existing[k] != getattr(body, k) for k in ("device", "width", "height")
            ) and first("SELECT id FROM zones WHERE camera=:c AND archived=0", c=id):
                raise HTTPException(
                    409,
                    "Remove existing boundaries and recalibrate when changing the device or view.",
                )
        try:
            with tx() as q:
                args = {**body.model_dump(), "id": id, "t": time.time()}
                if new:
                    q(
                        """INSERT INTO cameras(id,name,location,device,width,height,fps,created,updated,source,input_key,enabled)
                  VALUES(:id,:name,:location,:device,:width,:height,:fps,:t,:t,:source,:input_key,:enabled)""",
                        **args,
                    )
                elif not q(
                    """UPDATE cameras SET name=:name,location=:location,device=:device,width=:width,height=:height,
                    fps=:fps,enabled=:enabled,updated=:t WHERE id=:id AND archived=0 AND updated=:updated""",
                    **args,
                ).rowcount:
                    raise HTTPException(409, "Reload camera details.")
                audit(q, u["login"], "camera.create" if new else "camera.edit", id)
        except IntegrityError:
            raise HTTPException(409, "This input is already registered.")
    return detail(id)


@router.patch("/{id}")
def edit(id: str, body: Camera, u=Depends(auth.admin)):
    return save(id, body, u, False)


@router.delete("/{id}")
def archive(id: str, updated: float, u=Depends(auth.admin)):
    with lock, tx() as q:
        release_finished(id)
        if id in owners:
            raise HTTPException(409, "Stop monitoring before removing.")
        if not q(
            "UPDATE cameras SET archived=1 WHERE id=:id AND updated=:t AND archived=0",
            id=id,
            t=updated,
        ).rowcount:
            raise HTTPException(409, "Refresh and retry.")
        audit(q, u["login"], "camera.archive", id)
    return {"ok": True}


@router.post("/{id}/start")
def start(id: str, u=Depends(auth.operator), analyze: bool = True):
    return launch(id, u, analyze)


def launch(id, u, analyze):
    with lock:
        c = config(id)
        if not c["enabled"]:
            raise HTTPException(409, "Enable this source before starting it.")
        release_finished(id)
        if id not in owners:
            f = Feed(c, analyze)
            with tx() as q:
                q(
                    "INSERT INTO monitoring_sessions(id,camera,started) VALUES(:s,:id,:t)",
                    s=f.sid,
                    id=id,
                    t=f.started,
                )
                audit(q, u["login"], "camera.start", id)
            owners[id] = f
            f.renderer.start()
            f.capture.start()
            if analyze:
                f.analysis.thread.start()
        elif owners[id].analyze != analyze:
            raise HTTPException(409, "Stop the current session before changing mode.")
        return info(c)


@router.post("/{id}/stop")
def stop(id: str, u=Depends(auth.operator)):
    with lock:
        f = owners.get(id)
        if f:
            f.cancel.set()
            f.raw = f.jpeg = None
            f.analysis.image = None
            f.ready.set()
            f.analysis_frame.set()
            active_source = f.active_source
            if active_source and f.c["source"] != "webcam":
                active_source.abort()
            f.capture.join(7)
            f.renderer.join(2)
            if f.analysis.thread.is_alive():
                f.analysis.thread.join(2)
            incidents.interrupt(f.sid, "Monitoring stopped")
            if f.capture.is_alive() or f.renderer.is_alive() or f.analysis.thread.is_alive():
                raise HTTPException(503, "Device is still releasing. Retry stop.")
            with tx() as q:
                q(
                    "UPDATE monitoring_sessions SET ended=:t,reason='stopped' WHERE id=:id AND ended IS NULL",
                    t=time.time(),
                    id=f.sid,
                )
                audit(q, u["login"], "camera.stop", id)
            del owners[id]
        return detail(id)


@router.post("/{id}/test")
def probe(id: str, u=Depends(auth.operator)):
    with lock:
        release_finished(id)
        active = id in owners
        if not active:
            launch(id, u, False)
        try:
            end = clock() + 6
            while clock() < end:
                if owners[id].latest():
                    return detail(id)
                if owners[id].cancel.is_set():
                    break
                time.sleep(0.1)
            raise HTTPException(
                503, "No frames. Check source access, stream settings or recording format."
            )
        finally:
            if not active:
                stop(id, u)


@router.get("/{id}/snapshot")
def snapshot(id: str, u=Depends(auth.operator)):
    f = owners.get(id)
    img = f.latest() if f else None
    if not img:
        raise HTTPException(409, "No fresh image available.")
    return Response(
        img[3],
        media_type="image/jpeg",
        headers={"Content-Disposition": f'attachment; filename="camera-{int(img[1])}.jpg"'},
    )


@router.get("/{id}/stream")
async def stream(id: str, request: Request, preview: bool = False):
    f = owners.get(id)
    if not f:
        raise HTTPException(409, "Start monitoring first.")

    async def send():
        f.viewers += 1
        f.editors += int(preview)
        try:
            async for part in frames():
                yield part
        finally:
            f.viewers -= 1
            f.editors -= int(preview)

    async def frames():
        check = 0
        last = None
        while not f.cancel.is_set() and not await request.is_disconnected():
            if clock() > check:
                if not await asyncio.to_thread(auth.session, request.cookies.get("ss", "")):
                    return
                check = clock() + 2
            img = f.latest(preview)
            if img and (img[4], img[0]) != last:
                last = (img[4], img[0])
                yield (
                    b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                    + str(len(img[3])).encode()
                    + b"\r\n\r\n"
                    + img[3]
                    + b"\r\n"
                )
            await asyncio.sleep(0.008)

    return StreamingResponse(send(), media_type="multipart/x-mixed-replace; boundary=frame")


def recover():
    incidents.interrupt(reason="Service restarted")
    with tx() as q:
        q(
            "UPDATE monitoring_sessions SET ended=:t,reason='interrupted' WHERE ended IS NULL",
            t=time.time(),
        )


def shutdown():
    for id in list(owners):
        try:
            stop(id, {"login": "system"})
        except Exception:
            logging.getLogger(__name__).exception("Shutdown error")
