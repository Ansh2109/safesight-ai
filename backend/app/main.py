import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from filelock import FileLock
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import auth, camera, incidents, inputs, reports, rules
from .database import HOME, ROOT, engine, migrate

ORIGINS = {
    f"http://{host}:{port}" for host in ["localhost", "127.0.0.1"] for port in (8000, 5173, 8019)
}


@asynccontextmanager
async def lifespan(app):
    with FileLock(HOME / "server.lock", timeout=0):
        migrate()
        camera.recover()
        try:
            yield
        finally:
            camera.shutdown()
            engine.dispose()


app = FastAPI(title="SafeSight AI | Pre-event development", version="0.1.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
prefix = "/api/v1"
app.include_router(auth.router, prefix=prefix)
app.include_router(camera.router, prefix=prefix)
app.include_router(inputs.router, prefix=prefix)
app.include_router(rules.router, prefix=prefix)
app.include_router(incidents.router, prefix=prefix)
app.include_router(reports.router, prefix=prefix)


@app.middleware("http")
async def secure(request: Request, call_next):
    origin = request.headers.get("origin")
    if (origin and origin not in ORIGINS) or (
        request.method not in ("GET", "HEAD", "OPTIONS")
        and request.headers.get("x-safesight") != "1"
    ):
        return JSONResponse({"detail": "Untrusted request."}, 403)
    result = await call_next(request)
    result.headers["Cache-Control"] = "no-store"
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["X-Frame-Options"] = "DENY"
    result.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    return result


@app.exception_handler(RequestValidationError)
async def invalid(request, err):
    return JSONResponse(
        {"detail": "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in err.errors())}, 422
    )


@app.exception_handler(SQLAlchemyError)
async def db_error(request, err):
    logging.getLogger(__name__).error("Database operation failed: %s", type(err).__name__)
    return JSONResponse({"detail": "Database unavailable. Check storage and retry."}, 503)


@app.get(prefix + "/system/health")
def health() -> dict[str, str]:
    return {"status": "ok", "edition": "pre-event"}


dist = ROOT / "frontend/dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="dashboard")
