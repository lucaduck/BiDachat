from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import (
    CurrentSession,
    get_current_session,
    get_database_session,
    require_administrator,
)
from app.schemas.widget_origin import WidgetOriginCreate, WidgetOriginResponse
from app.services.widget_origin_service import (
    DuplicateWidgetOriginError,
    FixedWidgetOriginError,
    InsecureWidgetOriginError,
    InvalidWidgetOriginError,
    WidgetOriginNotFoundError,
    WidgetOriginService,
)

router = APIRouter(prefix="/widget-origins", tags=["widget origins"])


def _service(request: Request) -> WidgetOriginService:
    return WidgetOriginService(request.app.state.settings)


@router.get("", response_model=list[WidgetOriginResponse])
async def list_widget_origins(
    request: Request,
    _: Annotated[CurrentSession, Depends(get_current_session)],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> list[WidgetOriginResponse]:
    """Origins added from the panel; the fixed ones come from /settings."""
    origins = await _service(request).list_origins(session)
    return [WidgetOriginResponse.model_validate(item) for item in origins]


@router.post(
    "", response_model=WidgetOriginResponse, status_code=status.HTTP_201_CREATED
)
async def add_widget_origin(
    payload: WidgetOriginCreate,
    request: Request,
    current: Annotated[CurrentSession, Depends(require_administrator)],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> WidgetOriginResponse:
    try:
        item = await _service(request).add_origin(
            session,
            origin=payload.origin,
            note=payload.note,
            created_by=current.user.id,
        )
        await session.commit()
    except InvalidWidgetOriginError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Escribe solo el esquema y el dominio, por ejemplo https://dashboard.ejemplo.org.",
        ) from None
    except InsecureWidgetOriginError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="En producción el origen debe usar HTTPS.",
        ) from None
    except FixedWidgetOriginError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese origen ya está autorizado en la configuración del servidor.",
        ) from None
    except (DuplicateWidgetOriginError, IntegrityError):
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ese origen ya está autorizado.",
        ) from None
    await request.app.state.widget_origins.refresh()
    return WidgetOriginResponse.model_validate(item)


@router.delete("/{origin_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_widget_origin(
    origin_id: UUID,
    request: Request,
    _: Annotated[CurrentSession, Depends(require_administrator)],
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> Response:
    try:
        await _service(request).delete_origin(session, origin_id)
        await session.commit()
    except WidgetOriginNotFoundError:
        await session.rollback()
        raise HTTPException(status_code=404, detail="El origen no existe.") from None
    await request.app.state.widget_origins.refresh()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
