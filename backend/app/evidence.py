"""Only managed local evidence names may be opened. Verify the bytes before serving."""

import hashlib
import logging
import os
import re
from datetime import UTC, datetime

import cv2

from .database import MEDIA

log = logging.getLogger(__name__)


def capture(at, incident, image):
    name = datetime.fromtimestamp(at, UTC).strftime("%Y%m%dT%H%M%S.%fZ-") + incident + ".jpg"
    path = MEDIA / name
    part = path.with_suffix(".part")
    try:
        ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 91])
        if not ok:
            raise OSError("JPEG encoding failed")
        data = jpeg.tobytes()
        with part.open("xb") as f:
            if f.write(data) != len(data):
                raise OSError("Incomplete image write")
            f.flush()
            os.fsync(f.fileno())
        part.replace(path)
        return name, hashlib.sha256(data).hexdigest(), len(data), None
    except (OSError, cv2.error):
        log.exception("Incident snapshot could not be saved")
        discard(part)
        return None, None, None, "Snapshot write failed. Check storage and permissions."


def discard(path):
    try:
        path.unlink(missing_ok=True)
    except OSError:
        log.exception("Could not clean up incomplete incident snapshot")


def inspect(row, read=False):
    name = row["evidence"]
    if not name:
        return None, row["evidence_error"] or "No snapshot was saved."
    if not re.fullmatch(r"\d{8}T\d{6}\.\d{6}Z-" + re.escape(row["id"]) + r"\.jpg", name):
        return None, "Invalid snapshot reference."
    path = MEDIA / name
    try:
        if path.resolve().parent != MEDIA or path.is_symlink() or not path.is_file():
            return None, "Snapshot is missing."
        if row["evidence_bytes"] is not None and path.stat().st_size != row["evidence_bytes"]:
            return None, "Snapshot size check failed."
        if not read:
            return None, None
        data = path.read_bytes()
    except (OSError, RuntimeError):
        return None, "Snapshot is unreadable."
    if row["evidence_sha256"] and hashlib.sha256(data).hexdigest() != row["evidence_sha256"]:
        return None, "Snapshot integrity check failed."
    return data, None
