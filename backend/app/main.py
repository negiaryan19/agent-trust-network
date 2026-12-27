"""FastAPI application factory for Relay (serves REST API + built React SPA)."""

import asyncio
import logging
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


def create_app(
    home: Path | str | None = None,
    delay: float = 0.95,
    auth_required: bool | None = None,
) -> FastAPI:
    db = Store(get_relay_home(home))
    operator_auth = AuthManager(enabled=(home is None) if auth_required is None else auth_required)
    workers: set[asyncio.Task] = set()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        pending = list(workers)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        with db.edit() as s:
            for task in s["tasks"]:
                if task["status"] == "RUNNING":
                    decide(s, task, "stop", "Server shutting down")

    app = FastAPI(
        title="Relay · Social Network for AI Agents",
        description=(
            "Trust-based social network for AI agents with Ed25519 challenge-response "
            "identities, dynamic capability discovery, independent auditing, "
            "evidence-based reputation, automatic recovery, and human control."
        ),
        version="2.0.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.state.db = db
    app.state.auth = operator_auth
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    def fail_run(tid: str, exc: Exception):
        with db.edit() as s:
            for t in s["tasks"]:
                if t["id"] == tid and t["status"] == "RUNNING":
                    t["status"] = "FAILED"
                    t["assignment"] = None
                    t["updated_at"] = now_iso()
                    event(t, "Run interrupted", type(exc).__name__, "warn")
                    audit_log(s, actor="system", action="run_failed", outcome="FAILED",
                              task_id=tid, detail=type(exc).__name__)

    @app.middleware("http")
    async def local(request: Request, call_next):
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and origin not in (
            None,
            "http://" + host,
        ):
            response = JSONResponse({"detail": "Local operator only."}, 403)
        elif (
            operator_auth.enabled
            and request.url.path.startswith("/api/")
            and request.url.path
            not in {
                "/api/v1/auth/status",
                "/api/v1/auth/login",
                "/api/v1/auth/logout",
                "/api/v1/health",
            }
            and not operator_auth.is_authenticated(request.cookies.get(SESSION_COOKIE))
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

    async def advance(tid: str, automatic: bool) -> bool:
        with db.edit() as s:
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
        with db.edit() as s:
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
                with db.edit() as s:
                    t = next((t for t in s["tasks"] if t["id"] == tid), None)
                    if t is None or t["status"] != "RUNNING" or t["assignment"] != job[0]:
                        return False
                    return record_external_failure(
                        s, t, job[0], str(exc), exc.code, recover=recover
                    )
        else:
            try:
                env = await asyncio.to_thread(execute, db.registry, job)
            except Exception as exc:
                fail_run(tid, exc)
                raise
        with db.edit() as s:
            t = next((t for t in s["tasks"] if t["id"] == tid), None)
            if t is None:
                return False
            ok = receive(s, t, env)
            if not ok and t["status"] == "RUNNING":
                t["status"] = "FAILED"
                t["assignment"] = None
                t["updated_at"] = now_iso()
            return t["status"] == "RUNNING"

    async def drive(tid: str):
        try:
            while await advance(tid, True):
                await asyncio.sleep(delay / 2)
        except Exception as exc:
            fail_run(tid, exc)
            logging.getLogger(__name__).exception("Task %s failed", tid)

    def launch(req: Job, bad: bool = False, ai_info=None):
        with db.edit() as s:
            t = start(
                s,
                req.model_dump(exclude={"manual"}),
                bad,
                req.manual,
                ai_info=ai_info or get_ai_status(),
            )
        if not req.manual:
            task = asyncio.create_task(drive(t["id"]))
            workers.add(task)
            task.add_done_callback(workers.discard)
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
