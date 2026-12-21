from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_database_session
from app.api.queries import require_widget_origin
from app.core.rate_limit import SlidingWindowRateLimiter
from app.schemas.chatbot import PublicWidgetSettingsResponse, WidgetSettings
from app.services.chatbot_service import ChatbotNotFoundError, ChatbotService

router = APIRouter(tags=["widget"])
# Loaded once per dashboard page view, so it allows more requests than queries.
_requests = SlidingWindowRateLimiter(limit=60, window_seconds=60)


@router.get(
    "/chatbots/{chatbot_id}/widget-settings",
    response_model=PublicWidgetSettingsResponse,
    dependencies=[Depends(require_widget_origin)],
)
async def get_public_widget_settings(
    chatbot_id: UUID,
    request: Request,
    response: Response,
    session: Annotated[AsyncSession, Depends(get_database_session)],
) -> PublicWidgetSettingsResponse:
    key = (request.client.host if request.client else "unknown", chatbot_id)
    if not _requests.allow(key):
        raise HTTPException(
            status_code=429,
            detail="Demasiadas solicitudes. Inténtalo en un minuto.",
            headers={"Retry-After": "60"},
        )
    try:
        details = await ChatbotService(request.app.state.settings).get_chatbot(
            session, chatbot_id
        )
    except ChatbotNotFoundError as exc:
        raise HTTPException(
            status_code=404, detail="El chatbot solicitado no existe."
        ) from exc
    # Panel changes must show on the next page load (RF-51).
    response.headers["Cache-Control"] = "no-store"
    settings = WidgetSettings.model_validate(details.chatbot.widget_settings)
    return PublicWidgetSettingsResponse(
        title=details.chatbot.name, **settings.model_dump()
    )
