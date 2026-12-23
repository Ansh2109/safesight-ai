"""Phase 8. Public footage on isolated storage and loopback test servers only."""

import ipaddress
import json
import os
import re
import socketserver
import subprocess
import threading
import time
from contextlib import contextmanager

import cv2
import pytest
from fastapi.testclient import TestClient

from app import camera, inputs
from app.database import ROOT, first, tx
from app.main import app
from app.network import annexb, rtp_payload

public = pytest.mark.skipif(
    os.getenv("SS_MOTION") != "1", reason="Requires local public street video and FFmpeg"
)


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(inputs, "STORE", inputs.HOME / tmp_path.name)
    monkeypatch.setattr(inputs, "REGISTRY", tmp_path / "network.json")
    with TestClient(app, base_url="http://127.0.0.1:8000/api/v1/") as c:
        assert c.get("inputs").status_code == 401
        c.headers["x-safesight"] = "1"
        c.headers["x-csrf-token"] = c.post(
            "auth/setup", json={"login": "video-test", "password": "isolated-check-only"}
        ).json()["csrf"]
        yield c


def add(client, source, key, enabled=True):
    return client.post(
        "cameras",
        json={
            "name": "Test source",
            "location": "Isolated test",
            "source": source,
            "input_key": key,
            "width": 640,
            "height": 360,
            "fps": 20,
            "enabled": enabled,
        },
    )


def test_reject_invalid_inputs_and_duplicates(client):
    for bad in [
        "http://127.0.0.1:8000/",
        "http://example.com/a",
        "rtsp://10.10.1.2:0/a",
        "http://10.0.0.2/../a",
        "http://user:pass@192.168.1.2/video",
        "http://169.254.169.254/",
        "http://192.168.1.2/video?auth=test",
        "file:///c:/file",
    ]:
        with pytest.raises(ValueError):
            inputs.endpoint(bad)
    assert add(client, "rtsp", "unknown").status_code == 422
    assert add(client, "file", "../a.mp4").status_code == 422
    assert (
        client.post(
            "inputs/recording?extension=mp4",
            content=b"invalid",
            headers={"content-type": "application/octet-stream"},
        ).status_code
        == 422
    )
    assert not list(inputs.STORE.iterdir())
    inputs.REGISTRY.write_text(json.dumps({"gate": "http://192.168.1.222:8100/video"}))
    assert add(client, "rtsp", "gate").status_code == 422
    response = add(client, "http", "gate", False)
    assert response.is_success and "192.168." not in response.text
    assert add(client, "http", "gate").status_code == 409
    assert client.post("cameras/" + response.json()["id"] + "/start").status_code == 409


def test_admin_only_sources_and_secret_isolation(client, monkeypatch):
    inputs.REGISTRY.write_text(json.dumps({"gate": "rtsp://192.168.2.13/stream"}))
    monkeypatch.setenv("SS_BASIC_gate", "unit:local-test-only")
    assert "SS_BASIC_GATE" not in {k.upper() for k in inputs.process_options()["env"]}
    assert client.get("inputs").json() == [{"source": "rtsp", "key": "gate"}]
    result = add(client, "rtsp", "gate")
    assert (
        result.is_success and "local-test-only" not in result.text and "192.168." not in result.text
    )
    client.headers.pop("x-csrf-token")
    assert client.post("inputs/recording?extension=mp4", content=b"invalid").status_code == 403
    client.headers["x-csrf-token"] = client.get("auth/me").json()["csrf"]
    for role in ("VIEWER", "SUPERVISOR"):
        with tx() as q:
            q("UPDATE users SET role=:role", role=role)
        assert client.get("inputs").status_code == 403
        assert client.post("inputs/recording?extension=mp4", content=b"invalid").status_code == 403
        assert add(client, "http", "gate").status_code == 403


def test_rtp_packet_types_and_errors():
    assert annexb(b"\x7c\x85abc") + annexb(b"\x7c\x45def") == b"\0\0\0\1\x65abcdef"
    assert annexb(b"\x78\0\2ab\0\2cd") == b"\0\0\0\1ab\0\0\0\1cd"
    with pytest.raises(ValueError):
        annexb(b"\x78\0\4ab")
    with pytest.raises(ValueError):
        rtp_payload(b"bad", 96)


def transcode(path, codec, duration=2):
    subprocess.run(
        [
            inputs.executable("ffmpeg"),
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(ROOT / ".cache/street.webm"),
            "-t",
            str(duration),
            "-vf",
            "scale=480:270",
            "-an",
            "-c:v",
            codec,
            "-threads",
            "2",
            str(path),
        ],
        check=True,
        timeout=30,
        **inputs.process_options(),
    )
    return path.read_bytes()


def wait_for(client, path, predicate, timeout=8):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = client.get(path).json()
        if predicate(value):
            return value
        time.sleep(0.06)
    raise AssertionError((value["state"], value.get("message"), value.get("frames")))


@public
@pytest.mark.parametrize(
    ("ext", "codec"), [("mp4", "libx264"), ("mov", "libx264"), ("avi", "mjpeg")]
)
def test_recording_import_eof_restart_and_stop(client, tmp_path, ext, codec):
    data = transcode(tmp_path / ("clip." + ext), codec)
    result = client.post(
        "inputs/recording?extension=" + ext,
        content=data,
        headers={"content-type": "application/octet-stream"},
    )
    assert result.status_code == 200, result.text
    key = result.json()["key"]
    assert client.get("inputs").json() == [{"key": key, "source": "file"}]
    saved = add(client, "file", key).json()
    path = "cameras/" + saved["id"]
    start = client.post(path + "/start?analyze=false").json()
    running = wait_for(client, path, lambda r: r["state"] == "Playback" and r["media_time"] > 0.25)
    assert running["size"] == [480, 270] and running["duration"] > 1
    assert client.get(path + "/snapshot").content.startswith(b"\xff\xd8")
    end = wait_for(client, path, lambda r: r["state"] == "Ended")
    assert end["session"] is None and not end["reconnects"] and end["frames"] >= 25
    assert (
        first("SELECT reason FROM monitoring_sessions WHERE id=:id", id=start["session"])["reason"]
        == "End of recording"
    )
    assert client.get(path + "/snapshot").status_code == 409
    again = client.post(path + "/start?analyze=false").json()
    assert again["session"] != start["session"]
    wait_for(client, path, lambda r: r["frames"] > 2)
    assert client.post(path + "/stop").json()["state"] == "Stopped"
    assert not camera.owners
    if ext == "mp4":
        # Appending changes the checksum even when the movie still probes successfully.
        target = inputs.recording(key)
        target.write_bytes(data + b"changed")
        assert client.post(path + "/start?analyze=false").is_success
        failed = wait_for(client, path, lambda r: r["state"] == "Failed")
        assert failed["session"] is None and failed["frames"] == 0
        assert client.get(path + "/snapshot").status_code == 409


@contextmanager
def local_server(handler):
    with socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler) as server:
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_address[1]
        finally:
            server.shutdown()
            thread.join(2)


def frames():
    capture = cv2.VideoCapture(str(ROOT / ".cache/street.webm"))
    try:
        for _ in range(14):
            ok, im = capture.read()
            assert ok
            yield cv2.imencode(".jpg", cv2.resize(im, (480, 270)))[1].tobytes()
    finally:
        capture.release()


@public
def test_mjpeg_on_loopback_retries_recovers_and_releases(client, monkeypatch):
    monkeypatch.setattr(inputs, "LAN", [ipaddress.ip_network("127.0.0.0/8")])
    images = list(frames())
    requests = []

    class HTTP(socketserver.StreamRequestHandler):
        def handle(self):
            requests.append(self.rfile.readline().split()[1])
            try:
                self.wfile.write(
                    b"HTTP/1.0 200 OK\r\nContent-Type: multipart/x-mixed-replace; boundary=m\r\n\r\n"
                )
                for im in images * 3:
                    self.wfile.write(
                        b"--m\r\nContent-Type: image/jpeg\r\nContent-Length: "
                        + str(len(im)).encode()
                        + b"\r\n\r\n"
                        + im
                        + b"\r\n"
                    )
                    time.sleep(0.035)
            except OSError:
                return

    with local_server(HTTP) as port:
        inputs.REGISTRY.write_text(json.dumps({"mobile": f"http://127.0.0.1:{port}/cam"}))
        path = "cameras/" + add(client, "http", "mobile").json()["id"]
        initial = client.post(path + "/start?analyze=false").json()
        info = wait_for(client, path, lambda r: r["frames"] >= 4)
        assert info["size"] == [480, 270]
        second = wait_for(client, path, lambda r: r["reconnects"] >= 1 and r["frames"] > 2)
        assert second["session"] != initial["session"]
        assert requests == [b"/cam", b"/cam"]
        assert client.post(path + "/stop").is_success


@public
def test_rtsp_over_tcp_loopback_real_h264(client, monkeypatch, tmp_path):
    monkeypatch.setattr(inputs, "LAN", [ipaddress.ip_network("127.0.0.0/8")])
    data = transcode(tmp_path / "clip.h264", "libx264", 4)
    units = [u for u in re.split(b"\x00\x00\x00?\x01", data) if u]
    methods = []

    class RTSP(socketserver.StreamRequestHandler):
        def handle(self):
            try:
                for seq in range(1, 4):
                    method = self.rfile.readline().split()[0]
                    methods.append(method)
                    while self.rfile.readline() not in (b"\r\n", b""):
                        pass
                    sdp = (
                        b"v=0\r\nm=video 0 RTP/AVP 96\r\na=rtpmap:96 H264/90000\r\na=control:trackID=1\r\n"
                        if seq == 1
                        else b""
                    )
                    self.wfile.write(
                        f"RTSP/1.0 200 OK\r\nCSeq: {seq}\r\nTransport: RTP/AVP/TCP;unicast;interleaved=0-1\r\nSession: local\r\nContent-Length: {len(sdp)}\r\n\r\n".encode()
                        + sdp
                    )
                for i, unit in enumerate(units):
                    packet = (
                        b"\x80\xe0"
                        + i.to_bytes(2, "big")
                        + (i * 3003).to_bytes(4, "big")
                        + b"\0\0\0\1"
                        + unit
                    )
                    self.wfile.write(b"$\0" + len(packet).to_bytes(2, "big") + packet)
                    time.sleep(0.034)
            except OSError:
                return

    with local_server(RTSP) as port:
        inputs.REGISTRY.write_text(json.dumps({"entry": f"rtsp://127.0.0.1:{port}/video"}))
        path = "cameras/" + add(client, "rtsp", "entry").json()["id"]
        client.post(path + "/start?analyze=false")
        info = wait_for(client, path, lambda r: r["frames"] >= 4)
        assert info["size"] == [480, 270] and methods == [b"DESCRIBE", b"SETUP", b"PLAY"]
        assert client.post(path + "/stop").is_success
