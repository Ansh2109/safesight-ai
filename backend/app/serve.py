"""One local process. Close streams on shutdown even when browser tabs stay open."""

import asyncio
import os
import sys
import webbrowser
from http.client import HTTPConnection

import uvicorn

from . import camera
from .main import app


class Workstation(uvicorn.Server):
    def check(self):
        connection = HTTPConnection("127.0.0.1", 8000, timeout=8)
        try:
            for path, expected in (
                ("/", b"SafeSight AI"),
                ("/api/v1/system/health", b"pre-event"),
                ("/api/v1/auth/status", b"setup"),
            ):
                connection.request("GET", path)
                response = connection.getresponse()
                if response.status != 200 or expected not in response.read():
                    raise RuntimeError("Startup check failed for " + path)
                print(path, "OK")
        finally:
            connection.close()

    async def startup(self, sockets=None):
        await super().startup(sockets)
        if self.started and "--check" in sys.argv:
            await asyncio.to_thread(self.check)
            self.should_exit = True
            return
        if self.started and os.getenv("SS_BROWSER") == "1":
            webbrowser.open("http://127.0.0.1:8000/")

    async def shutdown(self, sockets=None):
        for feed in list(camera.owners.values()):
            feed.cancel.set()
        await super().shutdown(sockets)


if __name__ == "__main__":
    Workstation(
        uvicorn.Config(
            app, host="127.0.0.1", port=8000, timeout_graceful_shutdown=8, access_log=False
        )
    ).run()
