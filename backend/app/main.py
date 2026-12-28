"""FastAPI application factory for Relay (serves REST API, SSE stream, and React SPA)."""

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ai.provider import get_ai_status
from .auth import AuthManager, SESSION_COOKIE
from .config import FRONTEND_DIST_DIR, get_relay_home
from .core.orchestrator import (
    decide,
    dispatch,
    execute,
    receive,
    record_external_failure,
    start,
)
from .database import Store
from .identity.external_client import ExternalAgentError, invoke_external_agent
from .rate_limit import RateLimiter
from .routes import (
    a2a,
    agents,
    approvals,
    audit,
    auth,
    discovery,
    judge,
    reference,
    scenarios,
    tasks,
)
from .schemas.tasks import Job
from .services.event_service import audit_log, event, now_iso
from .session_manager import GUEST_COOKIE, GuestSessionManager, public_demo_enabled


def _allowed_hosts() -> list[str]:
    raw = os.getenv("RELAY_ALLOWED_HOSTS", "").strip()
    if not raw:
        return ["localhost", "127.0.0.1", "testserver"]
    return [h.strip() for h in raw.split(",") if h.strip()]


def _allowed_origins() -> set[str]:
    raw = os.getenv("RELAY_ALLOWED_ORIGINS", "").strip()
    return {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}


def create_app(
    home: Path | str | None = None,
    delay: float = 0.95,
    auth_required: bool | None = None,
) -> FastAPI:
    relay_home = get_relay_home(home)
    db = Store(relay_home)
    guests = GuestSessionManager(relay_home)
    operator_auth = AuthManager(
        enabled=(home is None) if auth_required is None else auth_required
    )
    limiters = {
        "demo": RateLimiter(max_requests=15, window_seconds=60),
        "reset": RateLimiter(max_requests=20, window_seconds=60),
        "scenario": RateLimiter(max_requests=30, window_seconds=60),
        "enrol": RateLimiter(max_requests=20, window_seconds=60),
    }
    workers: set[asyncio.Task] = set()
    worker_stores: dict[asyncio.Task, Store] = {}

    def retire_guest(store: Store):
        for task, task_store in list(worker_stores.items()):
            if task_store is store:
                task.cancel()

    guests.on_retire = retire_guest

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        pending = list(workers)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        for store in [db, *(entry[0] for entry in guests._stores.values())]:
            if store.path.exists():
                with store.edit() as s:
                    for task in s["tasks"]:
                        if task["status"] == "RUNNING":
                            decide(s, task, "stop", "Server shutting down")

    app = FastAPI(
        title="Relay · Social Network for AI Agents",
        description=(
            "Trust-based social network for AI agents with Ed25519 challenge-response "
            "identities, A2A Agent Card discovery, external HTTP execution, signed "
            "evidence bundles, independent auditing, automatic recovery, and human control."
        ),
        version="2.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.state.db = db
    app.state.guests = guests
    app.state.auth = operator_auth
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=_allowed_hosts())

    def fail_run(target_db: Store, tid: str, exc: Exception):
        with target_db.edit() as s:
            for t in s["tasks"]:
                if t["id"] == tid and t["status"] == "RUNNING":
                    t["status"] = "FAILED"
                    t["assignment"] = None
                    t["updated_at"] = now_iso()
                    event(t, "Run interrupted", type(exc).__name__, "warn")
                    audit_log(
                        s,
                        actor="system",
                        action="run_failed",
                        outcome="FAILED",
                        task_id=tid,
                        detail=type(exc).__name__,
                    )

    @app.middleware("http")
    async def local(request: Request, call_next):
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        trust_proxy = os.getenv("RELAY_TRUST_PROXY_HEADERS", "false").lower() in ("1", "true", "yes")
        fwd_proto = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower()
        scheme = fwd_proto if (trust_proxy and fwd_proto in ("http", "https")) else request.url.scheme
        extra_origins = _allowed_origins()
        allowed_origin_values = {None, f"{scheme}://{host}", f"http://{host}", f"https://{host}", *extra_origins}

        path = request.url.path
        client_ip = request.client.host if request.client else "local"

        # Default request.state.db to primary Store; swap to isolated guest Store when valid.
        is_operator = operator_auth.is_authenticated(request.cookies.get(SESSION_COOKIE))
        guest_cookie = request.cookies.get(GUEST_COOKIE)
        guest_entry = guests.get(guest_cookie) if public_demo_enabled() else None
        if guest_entry and (not is_operator or not operator_auth.enabled):
            request.state.db = guest_entry[1]
            request.state.guest_id = guest_entry[0]
        else:
            request.state.db = db
            request.state.guest_id = None

        public_api_paths = {
            "/api/v1/auth/status",
            "/api/v1/auth/login",
            "/api/v1/auth/logout",
            "/api/v1/demo/start",
            "/api/v1/health",
        }

        rate_bucket = None
        if request.method == "POST":
            if path == "/api/v1/demo/start":
                rate_bucket = "demo"
            elif path in ("/api/v1/sessions", "/api/sessions"):
                rate_bucket = "reset"
            elif path.startswith(("/api/v1/scenarios/", "/api/scenarios/")):
                rate_bucket = "scenario"
            elif path in ("/api/v1/agents/challenge", "/api/v1/agents/enrol"):
                rate_bucket = "enrol"

        if request.method in ("POST", "PUT", "PATCH", "DELETE") and (
            origin not in allowed_origin_values
        ):
            response = JSONResponse({"detail": "Origin not allowed."}, 403)
        elif rate_bucket and not (result := limiters[rate_bucket].check(client_ip))[0]:
            response = JSONResponse(
                {"detail": "Rate limit exceeded. Please slow down and try again."},
                429,
                headers={"Retry-After": str(result[1])},
            )
        elif (
            path.startswith("/api/")
            and path not in public_api_paths
            and guest_cookie
            and not guest_entry
            and not (operator_auth.enabled and is_operator)
            and public_demo_enabled()
        ):
            response = JSONResponse({"detail": "Invalid or expired demo session."}, 401)
        elif (
            operator_auth.enabled
            and path.startswith("/api/")
            and path not in public_api_paths
            and not is_operator
            and guest_entry is None
        ):
            response = JSONResponse({"detail": "Authentication required."}, 401)
        else:
            response = await call_next(request)

        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(ValueError)
    async def invalid(request: Request, exc: ValueError):
        return JSONResponse({"detail": str(exc)}, 409)

    async def advance(tid: str, automatic: bool, target_db: Store | None = None) -> bool:
        store = target_db or db
        with store.edit() as s:
            t = next((t for t in s["tasks"] if t["id"] == tid), None)
            if t is None and automatic:
                return False
            if t is None:
                raise ValueError("Unknown task")
            if automatic == t["manual"]:
                raise ValueError("Wrong run mode.")
            job = dispatch(s, t)
            agent_snapshot = dict(s["agents"][job[0]["actor"]]) if job else None
        if not job:
            return False
        if automatic:
            await asyncio.sleep(delay)
        with store.edit() as s:
            t = next((t for t in s["tasks"] if t["id"] == tid), None)
            if t is None or t["status"] != "RUNNING" or t["assignment"] != job[0]:
                return False
        if agent_snapshot and agent_snapshot.get("external_endpoint"):
            try:
                env = await asyncio.to_thread(
                    invoke_external_agent,
                    agent_snapshot["external_endpoint"],
                    agent_snapshot["public"],
                    job[0],
                    job[2],
                    kind="task",
                )
            except ExternalAgentError as exc:
                recover = exc.code in ("timeout", "connection_error", "http_error", "unhealthy")
                with store.edit() as s:
                    t = next((t for t in s["tasks"] if t["id"] == tid), None)
                    if t is None or t["status"] != "RUNNING" or t["assignment"] != job[0]:
                        return False
                    return record_external_failure(
                        s, t, job[0], str(exc), exc.code, recover=recover
                    )
        else:
            key_id = (
                agent_snapshot.get("active_key_id") or job[0]["actor"]
                if agent_snapshot
                else job[0]["actor"]
            )
            try:
                env = await asyncio.to_thread(execute, store.registry, job, key_id=key_id)
            except Exception as exc:
                fail_run(store, tid, exc)
                raise
        with store.edit() as s:
            t = next((t for t in s["tasks"] if t["id"] == tid), None)
            if t is None:
                return False
            ok = receive(s, t, env)
            if not ok and t["status"] == "RUNNING":
                t["status"] = "FAILED"
                t["assignment"] = None
                t["updated_at"] = now_iso()
            return t["status"] == "RUNNING"

    async def drive(tid: str, target_db: Store):
        try:
            while await advance(tid, True, target_db=target_db):
                await asyncio.sleep(delay / 2)
        except Exception as exc:
            fail_run(target_db, tid, exc)
            logging.getLogger(__name__).exception("Task %s failed", tid)

    def launch(req: Job, bad: bool = False, ai_info=None, target_db: Store | None = None):
        store = target_db or db
        with store.edit() as s:
            t = start(
                s,
                req.model_dump(exclude={"manual"}),
                bad,
                req.manual,
                ai_info=ai_info or get_ai_status(),
            )
        if not req.manual:
            task = asyncio.create_task(drive(t["id"], store))
            workers.add(task)
            worker_stores[task] = store
            task.add_done_callback(workers.discard)
            task.add_done_callback(lambda done: worker_stores.pop(done, None))
        return t

    app.state.advance = advance
    app.state.launch = launch

    app.include_router(a2a.router)
    app.include_router(audit.router)
    app.include_router(auth.router)
    app.include_router(agents.router)
    app.include_router(discovery.router)
    app.include_router(tasks.router)
    app.include_router(approvals.router)
    app.include_router(scenarios.router)
    app.include_router(judge.router)
    app.include_router(reference.router)

    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/", include_in_schema=False)
    async def serve_spa():
        index = FRONTEND_DIST_DIR / "index.html"
        if index.exists():
            return FileResponse(index)
        return JSONResponse(
            {
                "service": "Relay API",
                "status": "ok",
                "hint": "Run 'bash scripts/setup.sh' to build the React frontend into frontend/dist/.",
            }
        )

    return app
