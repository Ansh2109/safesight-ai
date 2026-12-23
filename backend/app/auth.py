import hashlib
import secrets
import time
from collections import deque
from threading import Lock

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .database import audit, first, tx, uid

router = APIRouter(prefix="/auth")
hasher = PasswordHasher()
attempts = deque(maxlen=10)
guard = Lock()


class Login(BaseModel):
    login: str = Field(pattern=r"^[A-Za-z0-9_.-]{2,48}$")
    password: str = Field(min_length=10, max_length=128)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def session(token):
    return first(
        """SELECT u.id,u.login,u.role,s.csrf FROM users u JOIN auth_sessions s ON s.user_id=u.id
    WHERE s.token=:token AND s.expires>:now AND u.enabled=1""",
        token=digest(token),
        now=time.time(),
    )


def current(request: Request):
    user = session(request.cookies.get("ss", ""))
    if not user:
        raise HTTPException(401, "Sign in to continue.")
    if request.method not in ("GET", "HEAD") and not secrets.compare_digest(
        user["csrf"], request.headers.get("x-csrf-token", "")
    ):
        raise HTTPException(403, "Reload the page and retry.")
    return user


def operator(u=Depends(current)):
    if u["role"] == "VIEWER":
        raise HTTPException(403, "Supervisor access required.")
    return u


def admin(u=Depends(current)):
    if u["role"] != "ADMIN":
        raise HTTPException(403, "Administrator access required.")
    return u


@router.get("/status")
def status():
    return {"setup": not bool(first("SELECT 1 FROM users LIMIT 1"))}


@router.get("/me")
def me(u=Depends(current)):
    return u


@router.post("/setup")
def setup(body: Login, response: Response):
    with guard, tx() as q:
        if q("SELECT 1 FROM users LIMIT 1").first():
            raise HTTPException(409, "An administrator already exists.")
        q(
            "INSERT INTO users VALUES(:id,:login,:pwd,'ADMIN',:now,1)",
            id=uid(),
            login=body.login,
            pwd=hasher.hash(body.password),
            now=time.time(),
        )
        audit(q, body.login, "setup")
    return login(body, response)


@router.post("/login")
def login(body: Login, response: Response):
    now = time.time()
    with guard:
        if len(attempts) == 10 and attempts[0] > now - 60:
            raise HTTPException(429, "Wait a minute before trying again.")
        attempts.append(now)
    row = first("SELECT * FROM users WHERE login=:login AND enabled=1", login=body.login)
    try:
        if not row or not hasher.verify(row["password"], body.password):
            raise VerificationError()
    except VerificationError:
        raise HTTPException(401, "Invalid credentials.")
    token = secrets.token_urlsafe(32)
    with tx() as q:
        q("DELETE FROM auth_sessions WHERE expires<=:now", now=now)
        q(
            "INSERT INTO auth_sessions VALUES(:token,:user,:csrf,:expires)",
            token=digest(token),
            user=row["id"],
            csrf=secrets.token_urlsafe(),
            expires=now + 28800,
        )
        audit(q, row["login"], "login")
    response.set_cookie("ss", token, httponly=True, samesite="strict", max_age=28800)
    return session(token)


@router.post("/logout")
def logout(request: Request, response: Response, u=Depends(current)):
    with tx() as q:
        q("DELETE FROM auth_sessions WHERE token=:t", t=digest(request.cookies["ss"]))
        audit(q, u["login"], "logout")
    response.delete_cookie("ss")
    return {"ok": True}
