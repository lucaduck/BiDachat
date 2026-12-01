from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    CurrentSession,
    get_database_session,
    require_administrator,
)
from app.schemas.user import UserCreate, UserResponse, UserUpdate
from app.services.authentication_service import AuthenticationService
from app.services.user_service import (
    DuplicateUserEmailError,
    LastActiveAdministratorError,
    UserNotFoundError,
    UserService,
)

router = APIRouter(prefix="/users", tags=["users"])


def _service(request: Request) -> UserService:
    return UserService(AuthenticationService(request.app.state.settings))


@router.get("", response_model=list[UserResponse])
async def list_users(
    request: Request,
    _: Annotated[CurrentSession, Depends(require_administrator)],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> list[UserResponse]:
    users = await _service(request).list_users(session)
    return [UserResponse.model_validate(user) for user in users]


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    request: Request,
    current: Annotated[CurrentSession, Depends(require_administrator)],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> UserResponse:
    try:
        user = await _service(request).create_user(
            session,
            email=payload.email,
            password=payload.password,
            role=payload.role,
            created_by=current.user.id,
        )
        await session.commit()
    except (DuplicateUserEmailError, IntegrityError):
        await session.rollback()
        raise _email_conflict() from None
    return UserResponse.model_validate(user)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: UUID,
    request: Request,
    _: Annotated[CurrentSession, Depends(require_administrator)],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> UserResponse:
    try:
        user = await _service(request).get_user(session, user_id)
    except UserNotFoundError:
        raise _not_found() from None
    return UserResponse.model_validate(user)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: UUID,
    payload: UserUpdate,
    request: Request,
    _: Annotated[CurrentSession, Depends(require_administrator)],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> UserResponse:
    try:
        user = await _service(request).update_user(
            session,
            user_id=user_id,
            email=payload.email,
            password=payload.password,
            is_active=payload.is_active,
            role=payload.role,
        )
        await session.commit()
        await session.refresh(user)
    except UserNotFoundError:
        await session.rollback()
        raise _not_found() from None
    except LastActiveAdministratorError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Debe quedar al menos un administrador activo.",
        ) from None
    except (DuplicateUserEmailError, IntegrityError):
        await session.rollback()
        raise _email_conflict() from None
    return UserResponse.model_validate(user)


def _not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="La cuenta no existe.")


def _email_conflict() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="Ya existe una cuenta con ese correo.",
    )
