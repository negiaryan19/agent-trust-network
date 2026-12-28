"""Local operator login, logout, guest demo session creation, and auth status endpoints."""

import os

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field

from ..auth import SESSION_COOKIE, SESSION_SECONDS
from ..schemas.agents import Strict
from ..services.event_service import audit_log
from ..session_manager import GUEST_COOKIE, guest_ttl_seconds, public_demo_enabled

router = APIRouter(tags=["authentication"])


class LoginInput(Strict):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


def _cookie_secure(request: Request) -> bool:
    mode = os.getenv("RELAY_COOKIE_SECURE", "auto").strip().lower()
    if mode in ("1", "true", "yes"):
        return True
    if mode in ("0", "false", "no"):
        return False
    trust_proxy = os.getenv("RELAY_TRUST_PROXY_HEADERS", "false").lower() in ("1", "true", "yes")
    fwd_proto = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower()
    if trust_proxy and fwd_proto:
        return fwd_proto == "https"
    return request.url.scheme == "https"


def _authenticated(request: Request) -> bool:
    token = request.cookies.get(SESSION_COOKIE)
    return request.app.state.auth.is_authenticated(token)


def _build_status(request: Request, authenticated: bool, *, is_guest: bool = False) -> dict:
    base = request.app.state.auth.public_status(authenticated)
    if public_demo_enabled():
        base = {
            **base,
            "public_demo_mode": True,
            "guest_session": is_guest,
            "authenticated": base["authenticated"] or is_guest,
        }
    return base


@router.get("/api/v1/auth/status")
async def status(request: Request):
    op_ok = _authenticated(request)
    is_guest = bool(getattr(request.state, "guest_id", None))
    return _build_status(request, op_ok, is_guest=is_guest)


@router.post("/api/v1/auth/login")
async def login(request: Request, credentials: LoginInput, response: Response):
    auth = request.app.state.auth
    if not auth.enabled:
        return _build_status(request, True)
    client_key = request.client.host if request.client else "local"
    if auth.is_rate_limited(client_key):
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Please wait a minute and try again.",
            headers={"Retry-After": str(auth.lockout_window_seconds)},
        )
    if not auth.verify_credentials(credentials.username, credentials.password):
        auth.record_login_failure(client_key)
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    auth.clear_login_failures(client_key)

    token = auth.create_session()
    response.delete_cookie(GUEST_COOKIE, path="/", samesite="strict")
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="strict",
        secure=_cookie_secure(request),
        path="/",
    )
    with request.app.state.db.edit() as state:
        audit_log(
            state,
            actor="human_operator",
            action="operator_login",
            outcome="AUTHENTICATED",
            detail="Local operator signed in.",
        )
    return _build_status(request, True, is_guest=False)


@router.post("/api/v1/demo/start")
async def start_guest_demo(request: Request, response: Response):
    if not public_demo_enabled():
        raise HTTPException(
            status_code=403,
            detail="Isolated guest demo mode is disabled (set RELAY_PUBLIC_DEMO_MODE=true).",
        )
    try:
        guest_id, store = request.app.state.guests.create()
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc), headers={"Retry-After": "60"}) from exc
    cookie_val = request.app.state.guests.make_cookie(guest_id)
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="strict")
    response.set_cookie(
        GUEST_COOKIE,
        cookie_val,
        max_age=guest_ttl_seconds(),
        httponly=True,
        samesite="strict",
        secure=_cookie_secure(request),
        path="/",
    )
    with store.edit() as s:
        audit_log(
            s,
            actor="guest_visitor",
            action="guest_demo_started",
            outcome="ISOLATED",
            detail=f"Started isolated guest sandbox session ({guest_id[:8]}).",
        )
    return _build_status(request, False, is_guest=True)


@router.post("/api/v1/auth/logout")
async def logout(request: Request, response: Response):
    auth = request.app.state.auth
    token = request.cookies.get(SESSION_COOKIE)
    was_authenticated = auth.is_authenticated(token)
    auth.revoke(token)
    guest_cookie = request.cookies.get(GUEST_COOKIE)
    if guest_cookie:
        request.app.state.guests.destroy(guest_cookie)
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="strict")
    response.delete_cookie(GUEST_COOKIE, path="/", samesite="strict")
    if was_authenticated and auth.enabled:
        with request.app.state.db.edit() as state:
            audit_log(
                state,
                actor="human_operator",
                action="operator_logout",
                outcome="SIGNED_OUT",
                detail="Local operator signed out.",
            )
    return _build_status(request, False, is_guest=False)
