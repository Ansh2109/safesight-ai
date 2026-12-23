"""Administrator-only enrolment. Runtime connects only to previously approved inputs."""

import asyncio
import hashlib
import ipaddress
import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request

from . import auth
from .database import HOME, audit, tx, uid

router = APIRouter(prefix="/inputs", dependencies=[Depends(auth.admin)])
STORE = HOME / "recordings"
REGISTRY = HOME / "network.json"
MAX_BYTES = 256 * 1024**2
LAN = [ipaddress.ip_network(prefix) for prefix in ("10.0.0.0/8", "192.168.0.0/16", "172.16.0.0/12")]


def endpoint(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:rtsp|http)://[0-9.]+(?::[0-9]{1,5})?/[a-zA-Z0-9_/.-]*", value
    ):
        raise ValueError(
            "Use a LAN IPv4 address and a path without credentials or query parameters."
        )
    url = urlsplit(value)
    host = ipaddress.IPv4Address(url.hostname)
    if not any(host in block for block in LAN) or url.port == 0 or ".." in url.path.split("/"):
        raise ValueError("Only local private IPv4 camera endpoints are supported.")
    return url


def registry():
    if not REGISTRY.exists():
        return {}
    try:
        data = json.loads(REGISTRY.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not all(
            re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", key) for key in data
        ):
            raise ValueError()
        urls = [endpoint(v) for v in data.values()]
        if len(
            {
                (u.scheme, u.hostname, u.port or (80 if u.scheme == "http" else 554), u.path)
                for u in urls
            }
        ) != len(data):
            raise ValueError()
        return data
    except (OSError, ValueError, TypeError):
        raise ValueError("Check the local network camera registry.") from None


def recording(key):
    if not re.fullmatch(r"[0-9a-f]{64}\.(mp4|mov|avi)", key):
        raise ValueError("Choose an imported recording.")
    path = STORE / key
    if (
        STORE.resolve().parent != HOME
        or path.is_symlink()
        or path.resolve().parent != STORE
        or not path.is_file()
    ):
        raise ValueError("Recording unavailable.")
    return path


def validate(source, key):
    if source == "webcam":
        if key:
            raise ValueError("Local cameras need a device index only.")
    elif source == "file":
        recording(key)
    elif source not in ("http", "rtsp") or endpoint(registry().get(key)).scheme != source:
        raise ValueError("Choose a matching authorised source.")


def executable(name):
    tool = shutil.which(name)
    if not tool or not Path(tool).is_absolute():
        raise ValueError("Install FFmpeg and FFprobe on PATH.")
    return tool


def process_options():
    # Do not pass camera credentials or unrelated application secrets to a child.
    return {
        "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0),
        "env": {
            k: v
            for k, v in os.environ.items()
            if k.upper() in ("SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH")
        },
    }


def file_args(path):
    with path.open("rb") as stream:
        header = stream.read(16)
    if path.suffix == ".avi":
        if header[:4] != b"RIFF" or header[8:12] != b"AVI ":
            raise ValueError("Expected an AVI container.")
        fmt = ["-f", "avi"]
    else:
        if header[4:8] != b"ftyp":
            raise ValueError("Expected MP4 or MOV with a file type header.")
        if (path.suffix == ".mov") != (header[8:12] == b"qt  "):
            raise ValueError("The file extension does not match its container.")
        fmt = ["-f", "mov", "-enable_drefs", "0", "-use_absolute_path", "0"]
    return ["-protocol_whitelist", "file", "-max_pixels", "8294400", *fmt, "-i", str(path)]


def probe(path):
    if not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("File exceeds 256 MiB or is empty.")
    executable("ffmpeg")
    command = [
        executable("ffprobe"),
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=codec_name,width,height,avg_frame_rate:format=duration",
        "-of",
        "json",
        *file_args(path),
    ]
    try:
        result = subprocess.run(
            command, capture_output=True, check=True, timeout=7, **process_options()
        )
        metadata = json.loads(result.stdout)
        stream = metadata["streams"][0]
        duration = float(metadata["format"]["duration"])
        num, den = map(int, stream["avg_frame_rate"].split("/"))
        if (
            stream["codec_name"] not in ("h264", "hevc", "mpeg4", "mjpeg", "mpeg2video")
            or not 0 < duration <= 1800
            or not 0 < num / den <= 120
            or not 32 <= stream["width"] <= 4096
            or not 32 <= stream["height"] <= 2160
            or stream["width"] * stream["height"] > 8294400
        ):
            raise ValueError()
        return duration
    except (
        OSError,
        KeyError,
        IndexError,
        ValueError,
        TypeError,
        ZeroDivisionError,
        subprocess.SubprocessError,
    ):
        raise ValueError(
            "Unsupported recording. Use a valid video up to 30 minutes and 3840 × 2160."
        ) from None


@router.get("")
def choices():
    files = [
        {"source": "file", "key": p.name}
        for p in STORE.glob("*")
        if re.fullmatch(r"[0-9a-f]{64}\.(mp4|mov|avi)", p.name)
        and p.is_file()
        and not p.is_symlink()
    ]
    try:
        approved = [{"source": endpoint(url).scheme, "key": key} for key, url in registry().items()]
    except ValueError as err:
        raise HTTPException(422, str(err)) from None
    return files + approved


@router.post("/recording")
async def upload(extension: str, request: Request, u=Depends(auth.admin)):
    if (
        extension not in ("mp4", "avi", "mov")
        or request.headers.get("content-type") != "application/octet-stream"
    ):
        raise HTTPException(415, "Choose a supported recording.")
    if (
        not request.headers.get("content-length", "").isdigit()
        or not 0 < int(request.headers["content-length"]) <= MAX_BYTES
    ):
        raise HTTPException(413, "Use a non-empty recording up to 256 MiB.")
    STORE.mkdir(exist_ok=True)
    if STORE.resolve().parent != HOME or STORE.is_symlink():
        raise HTTPException(409, "Invalid recording store.")
    temp = STORE / ("upload-" + uid() + "." + extension)
    digest = hashlib.sha256()
    try:
        with temp.open("xb") as stream:
            async for chunk in request.stream():
                if stream.tell() + len(chunk) > MAX_BYTES:
                    raise HTTPException(413, "Recording too large.")
                digest.update(chunk)
                await asyncio.to_thread(stream.write, chunk)
        duration = await asyncio.to_thread(probe, temp)
        key = digest.hexdigest() + "." + extension
        destination = STORE / key
        if destination.is_symlink():
            raise HTTPException(409, "Invalid recording reference.")
        if not destination.exists():
            temp.replace(destination)
        with tx() as q:
            audit(q, u["login"], "recording.import", key)
        return {"key": key, "duration": duration}
    except ValueError as err:
        raise HTTPException(422, str(err)) from None
    finally:
        temp.unlink(missing_ok=True)


if __name__ == "__main__":
    print("Approve an authorised LAN camera for this workstation. No connection is made here.")
    key = input("Short alias (letters, numbers and underscore): ").strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,39}", key):
        raise SystemExit("Use a short alias starting with a letter.")
    data = registry()
    if key in data:
        raise SystemExit("That alias is already registered.")
    url = input(
        "Exact http:// or rtsp:// IPv4 address, port and stream path (no passwords): "
    ).strip()
    try:
        parsed = endpoint(url)
        for value in data.values():
            other = endpoint(value)
            port = 80 if parsed.scheme == "http" else 554
            if (parsed.scheme, parsed.hostname, parsed.port or port, parsed.path) == (
                other.scheme,
                other.hostname,
                other.port or port,
                other.path,
            ):
                raise ValueError("That stream is already registered.")
    except ValueError as err:
        raise SystemExit(str(err)) from None
    data[key] = url
    tmp = REGISTRY.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(REGISTRY)
    print("Approved. Choose this alias under Cameras in SafeSight.")
