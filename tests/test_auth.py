"""Local operator authentication and session-cookie regression tests."""

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_operator_login_protects_workspace_api(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_OPERATOR_USERNAME", "judge")
    monkeypatch.setenv("RELAY_OPERATOR_PASSWORD", "strong-demo-password")

    with TestClient(create_app(tmp_path, 0, auth_required=True)) as client:
        status = client.get("/api/v1/auth/status").json()
        assert status == {
            "enabled": True,
            "authenticated": False,
            "username": "judge",
            "demo_mode": False,
            "session_hours": 8,
        }
        assert client.get("/").status_code == 200
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/state").status_code == 401
        assert client.get("/api/v1/export").status_code == 401

        rejected = client.post(
            "/api/v1/auth/login",
            json={"username": "judge", "password": "wrong"},
        )
        assert rejected.status_code == 401
        assert rejected.json()["detail"] == "Invalid username or password."
        assert "relay_session" not in client.cookies

        login = client.post(
            "/api/v1/auth/login",
            json={"username": "judge", "password": "strong-demo-password"},
        )
        assert login.status_code == 200
        assert login.json()["authenticated"] is True
        cookie = login.headers["set-cookie"].lower()
        assert "httponly" in cookie
        assert "samesite=strict" in cookie
        assert "max-age=28800" in cookie
        assert client.get("/api/state").status_code == 200
        assert client.get("/api/v1/export").status_code == 200

        logout = client.post("/api/v1/auth/logout")
        assert logout.status_code == 200
        assert logout.json()["authenticated"] is False
        assert client.get("/api/state").status_code == 401


def test_default_demo_access_and_origin_policy(tmp_path, monkeypatch):
    monkeypatch.delenv("RELAY_OPERATOR_USERNAME", raising=False)
    monkeypatch.delenv("RELAY_OPERATOR_PASSWORD", raising=False)

    with TestClient(create_app(tmp_path, 0, auth_required=True)) as client:
        status = client.get("/api/v1/auth/status").json()
        assert status["demo_mode"] is True
        assert status["username"] == "operator"

        blocked = client.post(
            "/api/v1/auth/login",
            json={"username": "operator", "password": "relay-demo"},
            headers={"origin": "http://untrusted.example"},
        )
        assert blocked.status_code == 403

        client.post(
            "/api/v1/auth/login",
            json={"username": "operator", "password": "relay-demo"},
        ).raise_for_status()
        events = client.get("/api/v1/audit?action=operator_login").json()["events"]
        assert len(events) == 1
        assert events[0]["outcome"] == "AUTHENTICATED"


def test_explicit_test_mode_can_disable_login(tmp_path):
    with TestClient(create_app(tmp_path, 0, auth_required=False)) as client:
        status = client.get("/api/v1/auth/status").json()
        assert status["enabled"] is False
        assert status["authenticated"] is True
        assert client.get("/api/state").status_code == 200


def test_non_ascii_credentials_and_login_rate_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_OPERATOR_USERNAME", "jüdge")
    monkeypatch.setenv("RELAY_OPERATOR_PASSWORD", "café-local")

    with TestClient(create_app(tmp_path, 0, auth_required=True)) as client:
        ok = client.post(
            "/api/v1/auth/login",
            json={"username": "jüdge", "password": "café-local"},
        )
        assert ok.status_code == 200
        client.post("/api/v1/auth/logout").raise_for_status()

        for _ in range(10):
            bad = client.post(
                "/api/v1/auth/login",
                json={"username": "jüdge", "password": "wrong"},
            )
            assert bad.status_code == 401

        limited = client.post(
            "/api/v1/auth/login",
            json={"username": "jüdge", "password": "café-local"},
        )
        assert limited.status_code == 429
        assert "retry-after" in {k.lower() for k in limited.headers}
