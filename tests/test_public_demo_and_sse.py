"""Phase 5 & 6 tests: SSE live updates, guest isolation, expiry, rate limits, and proxy config."""

import time

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_guest_sessions_are_isolated_and_tamper_protected(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("RELAY_SESSION_SECRET", "test-secret-key-for-isolation")

    app = create_app(tmp_path, 0, auth_required=True)
    with TestClient(app) as guest_a, TestClient(app) as guest_b, TestClient(app) as anon:
        # Guest A starts an isolated sandbox and runs impersonation
        ra = guest_a.post("/api/v1/demo/start")
        assert ra.status_code == 200
        assert ra.json()["authenticated"] is True
        assert ra.json()["guest_session"] is True
        cookie_a = guest_a.cookies.get("relay_guest")
        assert cookie_a
        id_a = guest_a.get("/api/v1/dashboard").json()["session_id"]
        guest_a.post("/api/v1/scenarios/impersonation").raise_for_status()
        assert guest_a.get("/api/v1/incidents").json()["count"] == 1

        # Guest B starts a completely separate sandbox -> zero leakage from Guest A!
        rb = guest_b.post("/api/v1/demo/start")
        assert rb.status_code == 200
        id_b = guest_b.get("/api/v1/dashboard").json()["session_id"]
        assert id_b != id_a
        assert guest_b.get("/api/v1/incidents").json()["count"] == 0

        # Primary operator DB is also completely untouched
        assert app.state.db.read()["incidents"] == []

        # Tampered guest cookie is rejected with 401
        anon.cookies.set("relay_guest", cookie_a[:-2] + "ff")
        assert anon.get("/api/v1/dashboard").status_code == 401

        # Resetting Guest A only resets Guest A, never Guest B
        guest_b.post("/api/v1/scenarios/impersonation").raise_for_status()
        guest_a.post("/api/v1/sessions").raise_for_status()
        assert guest_a.get("/api/v1/incidents").json()["count"] == 0
        assert guest_b.get("/api/v1/incidents").json()["count"] == 1


def test_guest_demo_disabled_by_default_and_expiry_cleanup(tmp_path, monkeypatch):
    monkeypatch.delenv("RELAY_PUBLIC_DEMO_MODE", raising=False)
    with TestClient(create_app(tmp_path / "off", 0, auth_required=True)) as client:
        assert client.post("/api/v1/demo/start").status_code == 403

    monkeypatch.setenv("RELAY_PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("RELAY_GUEST_TTL_SECONDS", "60")
    app = create_app(tmp_path / "ttl", 0, auth_required=True)
    with TestClient(app) as client:
        client.post("/api/v1/demo/start").raise_for_status()
        assert app.state.guests.active_count() == 1
        # Force expiry timestamp into the past
        for gid, (store, _) in list(app.state.guests._stores.items()):
            app.state.guests._stores[gid] = (store, time.time() - 10)
        assert app.state.guests.cleanup_expired() == 1
        assert app.state.guests.active_count() == 0
        assert client.get("/api/v1/dashboard").status_code == 401


def test_demo_start_rate_limit_and_proxy_secure_cookie(tmp_path, monkeypatch):
    monkeypatch.setenv("RELAY_PUBLIC_DEMO_MODE", "true")
    monkeypatch.setenv("RELAY_TRUST_PROXY_HEADERS", "true")
    with TestClient(create_app(tmp_path, 0, auth_required=True)) as client:
        first = client.post(
            "/api/v1/demo/start",
            headers={"x-forwarded-proto": "https"},
        )
        assert first.status_code == 200
        assert "secure" in first.headers["set-cookie"].lower()

        statuses = [client.post("/api/v1/demo/start").status_code for _ in range(16)]
        assert 429 in statuses


def test_sse_stream_emits_initial_state_event(tmp_path):
    with TestClient(create_app(tmp_path, 0, auth_required=False)) as client:
        with client.stream("GET", "/api/v1/stream") as resp:
            assert resp.status_code == 200
            assert resp.headers["content-type"].startswith("text/event-stream")
            lines = []
            for line in resp.iter_lines():
                lines.append(line)
                if line.startswith("data:"):
                    break
            assert "event: state" in lines
            assert any("session_id" in ln for ln in lines)
