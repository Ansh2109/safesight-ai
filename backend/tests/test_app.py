from fastapi.testclient import TestClient

from app.main import app


def test_foundation():
    with TestClient(app) as c:
        assert c.get("/api/v1/system/health").json()["status"] == "ok"
        assert c.get("/api/v1/auth/me").status_code == 401
        account = {"login": "alpha", "password": "for-tests-only"}
        assert c.post("/api/v1/auth/setup", json=account).status_code == 403
        c.headers["x-safesight"] = "1"
        r = c.post("/api/v1/auth/setup", json=account)
        assert r.json()["role"] == "ADMIN"
        assert c.post("/api/v1/auth/setup", json=account).status_code == 409
        assert c.post("/api/v1/auth/logout").status_code == 403
        c.headers["x-csrf-token"] = r.json()["csrf"]
        assert c.post("/api/v1/auth/logout").is_success
        assert c.get("/api/v1/auth/me").status_code == 401
        assert c.post("/api/v1/auth/login", json=account).is_success
