from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.session import Database
from app.models import User
from app.models.user import ADMINISTRATOR
from app.services.authentication_service import AuthenticationService

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class CurrentSession:
    user: User
    token: str
    family_id: UUID


def get_database(request: Request) -> Database:
    database = getattr(request.app.state, "database", None)
    if database is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El servicio de base de datos no está configurado.",
        )
    return database


async def get_database_session(
    database: Annotated[Database, Depends(get_database)],
) -> AsyncIterator[AsyncSession]:
    async with database.session() as session:
        yield session


async def get_current_session(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> CurrentSession:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized_error()

    token = credentials.credentials
    authenticated = await AuthenticationService(
        request.app.state.settings
    ).authenticate_access_token(session, token)
    if authenticated is None:
        raise _unauthorized_error()
    return CurrentSession(
        user=authenticated.user,
        token=token,
        family_id=authenticated.family_id,
    )


async def require_administrator(
    current: Annotated[CurrentSession, Depends(get_current_session)],
) -> CurrentSession:
    """Account management is for administrators only (RS-15).

    The role comes from the user row loaded for this request, so a change of
    profile applies immediately, whatever the panel shows.
    """
    if current.user.role != ADMINISTRATOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta acción requiere una cuenta de administrador.",
        )
    return current


def _unauthorized_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="No se pudo validar la sesión.",
        headers={"WWW-Authenticate": "Bearer"},
    )
