"""Local operator login, logout, and session status endpoints."""

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import Field

from ..auth import SESSION_COOKIE, SESSION_SECONDS
from ..schemas.agents import Strict
from ..services.event_service import audit_log

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])


class LoginInput(Strict):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


def _authenticated(request: Request) -> bool:
    token = request.cookies.get(SESSION_COOKIE)
    return request.app.state.auth.is_authenticated(token)


@router.get("/status")
async def status(request: Request):
    return request.app.state.auth.public_status(_authenticated(request))


@router.post("/login")
async def login(request: Request, credentials: LoginInput, response: Response):
    auth = request.app.state.auth
    if not auth.enabled:
        return auth.public_status(True)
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
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_SECONDS,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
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
    return auth.public_status(True)


@router.post("/logout")
async def logout(request: Request, response: Response):
    auth = request.app.state.auth
    token = request.cookies.get(SESSION_COOKIE)
    was_authenticated = auth.is_authenticated(token)
    auth.revoke(token)
    response.delete_cookie(SESSION_COOKIE, path="/", samesite="strict")
    if was_authenticated and auth.enabled:
        with request.app.state.db.edit() as state:
            audit_log(
                state,
                actor="human_operator",
                action="operator_logout",
                outcome="SIGNED_OUT",
                detail="Local operator signed out.",
            )
    return auth.public_status(False)
