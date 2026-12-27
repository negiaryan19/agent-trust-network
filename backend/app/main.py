"""FastAPI application factory for Relay (serves REST API + built React SPA)."""

import asyncio
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ai.provider import get_ai_status
from .config import FRONTEND_DIST_DIR, get_relay_home
from .core.orchestrator import dispatch, execute, get_task, receive, start
from .database import Store
from .routes import agents, approvals, audit, discovery, scenarios, tasks
from .schemas.tasks import Job
from .services.event_service import event


def create_app(home: Path | str | None = None, delay: float = 0.95) -> FastAPI:
    db = Store(get_relay_home(home))
    app = FastAPI(
        title="Relay · Social Network for AI Agents",
        description=(
            "Trust-based social network for AI agents with Ed25519 challenge-response "
            "identities, dynamic capability discovery, independent auditing, "
            "evidence-based reputation, automatic recovery, and human control."
        ),
        version="2.0.0",
    )
    app.state.db = db
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )
    workers: set[asyncio.Task] = set()

    @app.middleware("http")
    async def local(request: Request, call_next):
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and origin not in (
            None,
            "http://" + host,
        ):
            return JSONResponse({"detail": "Local operator only."}, 403)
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
            t = get_task(s, tid)
            if automatic == t["manual"]:
                raise ValueError("Wrong run mode.")
            job = dispatch(s, t)
        if not job:
            return False
        if automatic:
            await asyncio.sleep(delay)
        with db.edit() as s:
            t = get_task(s, tid)
            if t["status"] != "RUNNING" or t["assignment"] != job[0]:
                return False
        env = await asyncio.to_thread(execute, db.registry, job)
        with db.edit() as s:
            t = get_task(s, tid)
            ok = receive(s, t, env)
            if not ok and t["status"] == "RUNNING":
                t["status"] = "FAILED"
            return t["status"] == "RUNNING"

    async def drive(tid: str):
        try:
            while await advance(tid, True):
                await asyncio.sleep(delay / 2)
        except Exception as exc:
            with db.edit() as s:
                for t in s["tasks"]:
                    if t["id"] == tid and t["status"] == "RUNNING":
                        t["status"] = "FAILED"
                        event(t, "Run interrupted", type(exc).__name__, "warn")
            raise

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

    app.include_router(audit.router)
    app.include_router(agents.router)
    app.include_router(discovery.router)
    app.include_router(tasks.router)
    app.include_router(approvals.router)
    app.include_router(scenarios.router)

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
