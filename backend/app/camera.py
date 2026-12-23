"""One owner per physical camera. Readers only consume the newest complete frame."""

import asyncio
import logging
import threading
import time
from collections import deque

import cv2
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError

from . import auth, incidents
from .database import audit, first, rows, tx, uid
from .pipeline import Analysis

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
    device: int = Field(ge=0, le=15)
    width: int = Field(default=1280, ge=320, le=1920)
    height: int = Field(default=720, ge=240, le=1080)
    fps: int = Field(default=20, ge=5, le=30)
    updated: float | None = None


class Feed:
    def __init__(self, c):
        self.c = c
        self.id = c["id"]
        self.sid = uid()
        self.cancel = threading.Event()
        self.ready = threading.Event()
        self.raw = self.jpeg = None
        self.times = deque(maxlen=40)
        self.state = "Starting"
        self.message = ""
        self.count = 0
        self.started = time.time()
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
                cap = cv2.VideoCapture(self.c["device"], [cv2.CAP_DSHOW, cv2.CAP_MSMF][driver % 2])
                if not cap.isOpened():
                    raise OSError()
                cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
                for key, k in [("width", 3), ("height", 4), ("fps", 5)]:
                    cap.set(k, self.c[key])
                old = None
                moved = clock()
                warning = ""
                while not self.cancel.is_set():
                    begin = clock()
                    ok, img = cap.read()
                    if not ok or img is None or not img.size:
                        raise OSError()
                    now = clock()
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
                    self.raw = (self.count, time.time(), now, img, warning)
                    self.ready.set()
                    self.change("Degraded" if warning else "Live", warning)
                    delay = 1
                    self.cancel.wait(max(0, 1 / self.c["fps"] - (clock() - begin)))
            except Exception:
                logging.getLogger(__name__).exception("Camera read failed, scheduling a retry")
                self.raw = self.jpeg = None
                self.times.clear()
                self.change(
                    "Retrying", "Check Windows camera access, device index and other camera apps."
                )
                driver += 1
            finally:
                if cap is not None:
                    cap.release()
            self.cancel.wait(delay)
            delay = min(delay * 2, 15)

    def new_session(self):
        previous = self.sid
        sid = uid()
        now = time.time()
        incidents.interrupt(previous)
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
        self.started = now
        self.count = 0

    def render(self):
        while not self.cancel.is_set():
            self.ready.wait(0.25)
            self.ready.clear()
            frame = self.raw
            if frame is None or self.analysis.latest() or (self.jpeg and self.jpeg[0] == frame[0]):
                continue
            ok, data = cv2.imencode(".jpg", frame[3], [cv2.IMWRITE_JPEG_QUALITY, 82])
            if ok:
                self.jpeg = (*frame[:3], data.tobytes())

    def latest(self):
        image = self.analysis.latest() or self.jpeg
        return image if image and not self.cancel.is_set() and clock() - image[2] < 2 else None

    def status(self):
        img = self.latest()
        raw = self.raw
        times = list(self.times)
        hz = round((len(times) - 1) / (times[-1] - times[0]), 1) if img and len(times) > 1 else None
        state = (
            "Stopping"
            if self.cancel.is_set()
            else "Stale"
            if self.state in ("Live", "Degraded") and not img
            else self.state
        )
        return {
            "state": state,
            "message": self.message,
            "session": self.sid,
            "started": self.started,
            "ai": self.analysis.status(),
            "frames": self.count,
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


def save(id, body, u, new):
    with lock:
        if id in owners:
            raise HTTPException(409, "Stop monitoring before editing.")
        if not new:
            existing = config(id)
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
                        """INSERT INTO cameras(id,name,location,device,width,height,fps,created,updated)
                  VALUES(:id,:name,:location,:device,:width,:height,:fps,:t,:t)""",
                        **args,
                    )
                elif not q(
                    """UPDATE cameras SET name=:name,location=:location,device=:device,width=:width,height=:height,
                    fps=:fps,updated=:t WHERE id=:id AND archived=0 AND updated=:updated""",
                    **args,
                ).rowcount:
                    raise HTTPException(409, "Reload camera details.")
                audit(q, u["login"], "camera.create" if new else "camera.edit", id)
        except IntegrityError:
            raise HTTPException(409, "This device is already registered.")
    return detail(id)


@router.patch("/{id}")
def edit(id: str, body: Camera, u=Depends(auth.admin)):
    return save(id, body, u, False)


@router.delete("/{id}")
def archive(id: str, updated: float, u=Depends(auth.admin)):
    with lock, tx() as q:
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
def start(id: str, u=Depends(auth.operator)):
    return launch(id, u, True)


def launch(id, u, analyze):
    with lock:
        c = config(id)
        if id not in owners:
            f = Feed(c)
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
        return info(c)


@router.post("/{id}/stop")
def stop(id: str, u=Depends(auth.operator)):
    with lock:
        f = owners.get(id)
        if f:
            f.cancel.set()
            f.ready.set()
            f.capture.join(4)
            f.renderer.join(2)
            if f.analysis.thread.is_alive():
                f.analysis.thread.join(2)
            incidents.interrupt(f.sid)
            if f.capture.is_alive() or f.renderer.is_alive():
                raise HTTPException(503, "Device is still releasing. Retry stop.")
            with tx() as q:
                q(
                    "UPDATE monitoring_sessions SET ended=:t,reason='stopped' WHERE id=:id",
                    t=time.time(),
                    id=f.sid,
                )
                audit(q, u["login"], "camera.stop", id)
            del owners[id]
        return detail(id)


@router.post("/{id}/test")
def probe(id: str, u=Depends(auth.operator)):
    with lock:
        active = id in owners
        launch(id, u, False)
        try:
            end = clock() + 6
            while clock() < end:
                if owners[id].latest():
                    return detail(id)
                time.sleep(0.1)
            raise HTTPException(503, "No frames. Check the webcam and privacy settings.")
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
async def stream(id: str, request: Request):
    f = owners.get(id)
    if not f:
        raise HTTPException(409, "Start monitoring first.")

    async def send():
        check = 0
        last = 0
        while not f.cancel.is_set() and not await request.is_disconnected():
            if clock() > check:
                if not await asyncio.to_thread(auth.session, request.cookies.get("ss", "")):
                    return
                check = clock() + 2
            img = f.latest()
            if img and img[0] != last:
                last = img[0]
                yield (
                    b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                    + str(len(img[3])).encode()
                    + b"\r\n\r\n"
                    + img[3]
                    + b"\r\n"
                )
            await asyncio.sleep(0.025)

    return StreamingResponse(send(), media_type="multipart/x-mixed-replace; boundary=frame")


def recover():
    incidents.interrupt()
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
