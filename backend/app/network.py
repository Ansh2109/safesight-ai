"""Single-destination camera readers. No URL, socket or protocol access for the decoder."""

import base64
import http.client
import os
import re
import socket
import time

from .inputs import endpoint, registry

START = b"\x00\x00\x00\x01"


def read_exact(stream, n):
    data = stream.read(n)
    if len(data) != n:
        raise OSError("Stream ended")
    return data


def rtp_payload(packet, payload_type):
    if len(packet) < 12 or packet[0] >> 6 != 2 or (packet[1] & 127) != payload_type:
        raise ValueError("Unsupported RTP header")
    offset = 12 + 4 * (packet[0] & 15)
    if packet[0] & 16:
        offset += 4 + 4 * int.from_bytes(packet[offset + 2 : offset + 4], "big")
    end = len(packet) - (packet[-1] if packet[0] & 32 else 0)
    if end <= offset:
        raise ValueError("Empty RTP payload")
    return packet[offset:end]


def annexb(data):
    """RFC 6184 non-interleaved H.264. The FFmpeg pipe accepts Annex B."""
    kind = data[0] & 31
    if 1 <= kind <= 23:
        return START + data
    if kind == 28 and len(data) > 2:
        prefix = START + bytes([(data[0] & 224) | (data[1] & 31)]) if data[1] & 128 else b""
        return prefix + data[2:]
    if kind == 24:
        out = bytearray()
        i = 1
        while i < len(data):
            size = int.from_bytes(data[i : i + 2], "big")
            i += 2
            if size == 0 or i + size > len(data):
                raise ValueError("Truncated aggregate")
            out.extend(START + data[i : i + size])
            i += size
        return bytes(out)
    raise ValueError("Unsupported H.264 packet")


class Network:
    def __init__(self, key):
        self.url = endpoint(registry()[key])
        # An operator may explicitly supply a read-only account via the server environment.
        secret = os.getenv("SS_BASIC_" + key)
        self.auth = "Basic " + base64.b64encode(secret.encode()).decode() if secret else None
        self.sock = None

    def close(self):
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.sock.close()


class MobileIPCameraSource(Network):
    fmt = "mjpeg"

    def pump(self, stream):
        if self.url.scheme != "http":
            raise ValueError()
        client = http.client.HTTPConnection(self.url.hostname, self.url.port or 80, timeout=4)
        try:
            client.connect()
            self.sock = client.sock
            client.request(
                "GET", self.url.path, headers={"Authorization": self.auth} if self.auth else {}
            )
            with client.getresponse() as response:
                if (
                    response.status != 200
                    or response.headers.get_content_type() != "multipart/x-mixed-replace"
                ):
                    raise ValueError("Expected MJPEG")
                while block := response.read1(32768):
                    stream.write(block)
                    stream.flush()
        finally:
            client.close()


class RTSPSource(Network):
    """RTSP 1.0, H.264 over interleaved TCP. No redirects, DNS or UDP negotiation."""

    fmt = "h264"

    def request(self, method, target, extra=""):
        self.number += 1
        lines = f"{method} {target} RTSP/1.0\r\nCSeq: {self.number}\r\n"
        if self.auth:
            lines += f"Authorization: {self.auth}\r\n"
        if self.session:
            lines += f"Session: {self.session}\r\n"
        self.sock.sendall((lines + extra + "\r\n").encode("ascii"))

    def response(self, stream):
        if not stream.readline(1024).startswith(b"TSP/1.0 200 "):
            raise ValueError("Camera refused RTSP request")
        headers = {}
        for _ in range(48):
            line = stream.readline(4096)
            if line == b"\r\n":
                break
            name, value = line.decode("ascii").split(":", 1)
            headers[name.lower()] = value.strip()
        else:
            raise ValueError("Invalid RTSP headers")
        n = int(headers.get("content-length", "0"))
        if not 0 <= n <= 65536:
            raise ValueError("Invalid SDP size")
        return headers, read_exact(stream, n).decode("ascii")

    def handshake(self, stream, method, target, extra=""):
        self.request(method, target, extra)
        if read_exact(stream, 1) != b"R":
            raise ValueError("Invalid RTSP reply")
        return self.response(stream)

    def pump(self, output):
        if self.url.scheme != "rtsp":
            raise ValueError()
        self.sock = socket.create_connection((self.url.hostname, self.url.port or 554), timeout=4)
        self.session = ""
        self.number = 0
        target = self.url.geturl()
        with self.sock.makefile("rb") as stream:
            headers, sdp = self.handshake(stream, "DESCRIBE", target, "Accept: application/sdp\r\n")
            video = next(s for s in re.split(r"(?m)^m=", sdp) if s.startswith("video "))
            payload = int(re.search(r"(?im)^a=rtpmap:(\d+) H264/90000", video)[1])
            params = re.search(r"sprop-parameter-sets=([A-Za-z0-9+/=,]+)", video)
            if params:
                for item in params[1].split(","):
                    output.write(START + base64.b64decode(item, validate=True))
            control = re.search(r"(?m)^a=control:([^\r\n]+)", video)
            track = target
            if control and control[1] != "*":
                path = control[1]
                base = headers.get("content-base", target).rstrip("/")
                track = path if path.startswith("rtsp://") else base + "/" + path.lstrip("/")
                if (
                    not re.fullmatch(r"rtsp://[0-9.:]+/[A-Za-z0-9_./=-]+", track)
                    or not track.startswith("rtsp://" + self.url.netloc + "/")
                    or ".." in track
                ):
                    raise ValueError("Invalid track address")
            info, _ = self.handshake(
                stream, "SETUP", track, "Transport: RTP/AVP/TCP;unicast;interleaved=0-1\r\n"
            )
            if "interleaved=0-1" not in info.get("transport", "").lower():
                raise ValueError("TCP required")
            self.session = info["session"].split(";")[0]
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", self.session):
                raise ValueError()
            self.handshake(stream, "PLAY", target)
            ping = time.monotonic() + 15
            while True:
                if time.monotonic() >= ping:
                    self.request("OPTIONS", target)
                    ping = time.monotonic() + 15
                mark = read_exact(stream, 1)
                if mark == b"R":
                    self.response(stream)
                    continue
                if mark != b"$":
                    raise ValueError("Expected interleaved media")
                header = read_exact(stream, 3)
                data = read_exact(stream, int.from_bytes(header[1:], "big"))
                if header[0] == 0:
                    output.write(annexb(rtp_payload(data, payload)))
                    if data[1] & 128:
                        output.flush()
