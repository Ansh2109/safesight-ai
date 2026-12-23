"""A bounded frame source per owner. Process isolation for untrusted media."""

import hashlib
import http.client
import queue
import re
import subprocess
import threading
import time

import cv2
import numpy as np

from . import inputs
from .network import MobileIPCameraSource, RTSPSource, read_exact


class WebcamSource:
    duration = None
    position = None

    def __init__(self, camera, driver):
        self.c = camera
        self.backend = "Media Foundation" if driver % 2 == 0 else "DirectShow"
        self.api = [cv2.CAP_MSMF, cv2.CAP_DSHOW][driver % 2]
        self.cap = None

    def open(self):
        self.cap = cv2.VideoCapture(self.c["device"], self.api)
        if not self.cap.isOpened():
            raise OSError("Device unavailable")
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        for key, k in [("width", 3), ("height", 4), ("fps", 5)]:
            self.cap.set(k, self.c[key])

    def read(self):
        valid, image = self.cap.read()
        if not valid:
            raise OSError("No camera frame")
        return image

    def close(self):
        if self.cap is not None:
            self.cap.release()


class DecodedSource:
    duration = None
    position = None
    link = None
    file = False

    def __init__(self, camera):
        self.c = camera
        self.proc = None
        self.done = threading.Event()
        self.frames = queue.Queue(maxsize=2)
        self.stamps = queue.Queue(maxsize=8)
        self.workers = []

    def start_worker(self, func):
        worker = threading.Thread(target=func, daemon=True)
        self.workers.append(worker)
        worker.start()

    def args(self):
        self.link = (RTSPSource if self.c["source"] == "rtsp" else MobileIPCameraSource)(
            self.c["input_key"]
        )
        self.backend = "RTSP · H.264/TCP" if self.c["source"] == "rtsp" else "HTTP · MJPEG"
        return [
            "-protocol_whitelist",
            "pipe",
            "-probesize",
            "32768",
            "-analyzeduration",
            "100000",
            "-f",
            self.link.fmt,
            "-i",
            "pipe:0",
        ]

    def open(self):
        args = self.args()
        vf = (
            ("showinfo," if self.file else "")
            + f"scale=w='min(iw,{self.c['width']})':h='min(ih,{self.c['height']})':force_original_aspect_ratio=decrease"
        )
        self.proc = subprocess.Popen(
            [
                inputs.executable("ffmpeg"),
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "info" if self.file else "error",
                "-threads",
                "2",
                "-filter_threads",
                "1",
                "-max_pixels",
                "8294400",
                *args,
                "-map",
                "0:v:0",
                "-an",
                "-sn",
                "-dn",
                "-vf",
                vf,
                "-fps_mode",
                "passthrough",
                "-c:v",
                "ppm",
                "-f",
                "image2pipe",
                "pipe:1",
            ],
            stdin=subprocess.DEVNULL if self.file else subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE if self.file else subprocess.DEVNULL,
            **inputs.process_options(),
        )
        self.start_worker(self.timestamps if self.file else self.network)
        self.start_worker(self.decode)

    def network(self):
        try:
            with self.proc.stdin as stream:
                self.link.pump(stream)
        except (
            OSError,
            ValueError,
            StopIteration,
            KeyError,
            IndexError,
            TypeError,
            http.client.HTTPException,
        ):
            # Never log request headers, endpoint paths or decoder diagnostics.
            self.enqueue(self.frames, OSError("Camera connection interrupted"))
        finally:
            self.link.close()

    def enqueue(self, target, item):
        while not self.done.is_set():
            try:
                target.put(item, timeout=0.2)
                return
            except queue.Full:
                if not self.file:
                    try:
                        target.get_nowait()
                    except queue.Empty:
                        pass

    def timestamps(self):
        with self.proc.stderr as err:
            while not self.done.is_set() and (line := err.readline(4096)):
                if b"showinfo" in line and (
                    match := re.search(rb"\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:(\S+)", line)
                ):
                    self.enqueue(self.stamps, match[1])

    def decode(self):
        try:
            with self.proc.stdout as stream:
                while not self.done.is_set():
                    header = stream.readline(12)
                    if not header and self.file and self.proc.wait(2) == 0:
                        self.enqueue(self.frames, EOFError())
                        return
                    if header != b"P6\n":
                        raise ValueError()
                    w, h = map(int, stream.readline(32).split())
                    if not 0 < w <= 1920 or not 0 < h <= 1080 or stream.readline(8) != b"255\n":
                        raise ValueError()
                    rgb = np.frombuffer(read_exact(stream, w * h * 3), np.uint8).reshape(h, w, 3)
                    stamp = float(self.stamps.get(timeout=2)) if self.file else None
                    self.enqueue(self.frames, (cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), stamp))
        except (OSError, ValueError, queue.Empty, subprocess.SubprocessError, cv2.error):
            self.enqueue(self.frames, OSError("No usable decoded frames"))

    def read(self):
        try:
            result = self.frames.get(timeout=5)
        except queue.Empty:
            raise OSError("Decoder timeout") from None
        if isinstance(result, Exception):
            raise result
        img, self.position = result
        return img

    def abort(self):
        self.done.set()
        try:
            self.frames.put_nowait(OSError("Stopped"))
        except queue.Full:
            return

    def close(self):
        self.abort()
        if self.link:
            self.link.close()
        if self.proc is not None:
            if self.proc.poll() is None:
                self.proc.kill()
            self.proc.wait(timeout=2)
        for thread in self.workers:
            thread.join(0.5)


class VideoFileSource(DecodedSource):
    file = True
    backend = "Recording · FFmpeg"

    def args(self):
        path = inputs.recording(self.c["input_key"])
        self.duration = inputs.probe(path)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != path.stem:
                raise ValueError("Recording changed")
        return inputs.file_args(path)

    def read(self):
        previous = self.position
        try:
            frame = super().read()
        except EOFError:
            if previous is None or previous + 1 < self.duration:
                raise OSError("Truncated recording") from None
            raise
        if not 0 <= self.position <= 1800 or (previous is not None and self.position < previous):
            raise ValueError("Invalid media time")
        return frame


def source_for(camera, driver):
    source = camera.get("source", "webcam")
    if source == "webcam":
        return WebcamSource(camera, driver)
    inputs.validate(source, camera["input_key"])
    return VideoFileSource(camera) if source == "file" else DecodedSource(camera)


def paced(feed, source):
    """Limit delivery without sleeping between live reads or replaying stale images."""
    interval = 1 / feed.c["fps"]
    start = due = last = None
    while not feed.cancel.is_set():
        image = source.read()
        now = time.monotonic()
        if source.position is None:
            stamp = now
        else:
            if start is None:
                start = now - source.position
            stamp = source.position
            if feed.cancel.wait(max(0, start + stamp - now)):
                return
        if due is not None and stamp + 0.001 < due:
            # Some devices deliver duplicate buffers before the next exposure.
            if last is not None and stamp - last < 0.001:
                feed.cancel.wait(0.001)
            last = stamp
            continue
        due = (stamp if due is None or stamp - due > interval else due) + interval
        last = stamp
        yield image
