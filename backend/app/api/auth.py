from datetime import UTC, datetime
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    CurrentSession,
    get_current_session,
    get_database_session,
)
from app.core.config import Settings
from app.schemas.auth import LoginRequest, SessionResponse
from app.services.authentication_service import AuthenticationService, IssuedSession
from app.services.login_rate_limit_service import LoginRateLimitService

REFRESH_COOKIE_NAME = "bidachat_refresh"
REFRESH_COOKIE_PATH = "/api/v1/auth"

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=SessionResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> SessionResponse:
    settings: Settings = request.app.state.settings
    now = datetime.now(UTC)
    limiter = LoginRateLimitService()
    attempts = await limiter.check(session, payload.email, now)
    if isinstance(attempts, int):
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Demasiados intentos de inicio de sesión. Inténtalo más tarde.",
            headers={"Retry-After": str(attempts)},
        )
    issued = await AuthenticationService(settings).login(
        session,
        email=payload.email,
        password=payload.password,
        now=now,
    )
    if issued is None:
        limiter.record_failure(attempts)
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Las credenciales no son válidas.",
        )

    await limiter.clear_account(session, attempts)
    await session.commit()
    _set_refresh_cookie(response, issued, settings)
    return _session_response(issued)


@router.post("/refresh", response_model=SessionResponse)
async def refresh(
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_database_session)],
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)] = None,
) -> SessionResponse:
    _require_same_origin(request)
    settings: Settings = request.app.state.settings
    if not refresh_token:
        _delete_refresh_cookie(response, settings)
        raise _unauthorized()

    issued = await AuthenticationService(settings).refresh(session, refresh_token)
    if issued is None:
        await session.commit()
        _delete_refresh_cookie(response, settings)
        raise _unauthorized()

    await session.commit()
    _set_refresh_cookie(response, issued, settings)
    return _session_response(issued)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    current_session: Annotated[CurrentSession, Depends(get_current_session)],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> Response:
    _require_same_origin(request)
    settings: Settings = request.app.state.settings
    await AuthenticationService(settings).revoke_family(
        session,
        current_session.family_id,
    )
    await session.commit()
    _delete_refresh_cookie(response, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


def _session_response(issued: IssuedSession) -> SessionResponse:
    return SessionResponse(
        access_token=issued.access_token,
        expires_at=issued.access_expires_at,
        role=issued.role,
    )


def _set_refresh_cookie(
    response: Response,
    issued: IssuedSession,
    settings: Settings,
) -> None:
    max_age = max(
        0,
        int((issued.refresh_expires_at - datetime.now(UTC)).total_seconds()),
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=issued.refresh_token,
        max_age=max_age,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
        path=REFRESH_COOKIE_PATH,
    )


def _delete_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
        path=REFRESH_COOKIE_PATH,
    )


def _require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La solicitud debe provenir del mismo origen.",
        )
    parsed = urlsplit(origin)
    if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Origen no válido."
        )
    forwarded_proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    expected = f"{forwarded_proto}://{request.headers.get('host', request.url.netloc)}"
    if origin.rstrip("/") != expected.rstrip("/"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La solicitud debe provenir del mismo origen.",
        )


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No se pudo validar la sesión.",
        headers={"WWW-Authenticate": "Bearer"},
    )
