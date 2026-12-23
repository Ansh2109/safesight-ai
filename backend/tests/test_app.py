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


def test_database_reopens_after_startup():
    """Run migrations twice and check the account survives an app restart."""
    credentials = {"login": "restart-check", "password": "temporary-test-password"}
    with TestClient(app) as first:
        first.headers["x-safesight"] = "1"
        assert first.get("/api/v1/auth/status").json() == {"setup": True}
        created = first.post("/api/v1/auth/setup", json=credentials)
        assert created.status_code == 200
        user_id = created.json()["id"]

    with TestClient(app) as reopened:
        reopened.headers["x-safesight"] = "1"
        assert reopened.get("/api/v1/auth/status").json() == {"setup": False}
        assert reopened.get("/api/v1/auth/me").status_code == 401
        signed_in = reopened.post("/api/v1/auth/login", json=credentials)
        assert signed_in.status_code == 200
        assert signed_in.json()["id"] == user_id
