import json
import logging
from collections.abc import AsyncIterator
from contextlib import aclosing
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from app.api.dependencies import get_database
from app.core.rate_limit import SlidingWindowRateLimiter
from app.database.session import Database
from app.llm.provider import ProviderError
from app.schemas.query import QueryRequest, QueryResponse, QuerySourceResponse
from app.services.conversation_service import (
    AnswerDelta,
    ConversationEvent,
    ConversationService,
    QueryFinished,
    QueryStarted,
)
from app.services.query_service import ChatbotQueryNotFoundError
from app.services.widget_identity_service import (
    InvalidWidgetIdentityError,
    verify_widget_identity,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["queries"])
_requests = SlidingWindowRateLimiter(limit=10, window_seconds=60)
UNAVAILABLE = "El asistente no está disponible en este momento."


async def require_widget_origin(request: Request) -> str:
    origins = request.headers.getlist("origin")
    allowed = request.app.state.widget_origins
    await allowed.ensure_fresh()
    if len(origins) != 1 or not origins[0] or not allowed.allows(origins[0]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Este origen no está autorizado para consultar el chatbot.",
        )
    return origins[0]


def _check_query_limit(client: str) -> None:
    if not _requests.allow(client):
        raise HTTPException(
            status_code=429,
            detail="Demasiadas consultas. Inténtalo en un minuto.",
            headers={"Retry-After": "60"},
        )


@router.post(
    "/chatbots/{chatbot_id}/queries",
    response_model=QueryResponse,
    responses={
        200: {
            "description": (
                "JSON con la respuesta completa. Si la petición envía "
                "`Accept: text/event-stream`, la respuesta se transmite como "
                "eventos `start`, `delta`, `done` o `error` (RF-46)."
            ),
            "content": {"text/event-stream": {}},
        }
    },
)
async def create_query(
    chatbot_id: UUID,
    payload: QueryRequest,
    request: Request,
    origin: Annotated[str, Depends(require_widget_origin)],
    database: Annotated[Database, Depends(get_database)],
):
    _check_query_limit(request.client.host if request.client else "unknown")
    try:
        identity_hash = (
            verify_widget_identity(
                request.app.state.settings,
                chatbot_id=chatbot_id,
                origin=origin,
                token=payload.identity_token,
            )
            if payload.identity_token is not None
            else None
        )
    except InvalidWidgetIdentityError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="La identidad del sitio no es válida o ha vencido.",
        ) from exc

    events = _conversation_events(
        database,
        ConversationService(request.app.state.settings),
        chatbot_id=chatbot_id,
        question=payload.question,
        page_context=payload.page_context,
        conversation_id=payload.conversation_id,
        origin=origin,
        identity_hash=identity_hash,
        image=payload.image_bytes(),
        image_mime_type=payload.image_mime_type,
    )
    try:
        # Errors before the answer starts keep their HTTP status codes.
        started = await anext(events)
    except ChatbotQueryNotFoundError as exc:
        await events.aclose()
        raise HTTPException(
            status_code=404, detail="El chatbot solicitado no existe."
        ) from exc

    if "text/event-stream" in request.headers.get("accept", ""):
        return StreamingResponse(
            _server_sent_events(started, events),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    finished: QueryFinished | None = None
    try:
        async for event in events:
            if isinstance(event, QueryFinished):
                finished = event
    except ProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=UNAVAILABLE
        ) from exc
    finally:
        await events.aclose()
    if finished is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=UNAVAILABLE
        )
    return query_response(finished)


async def _conversation_events(
    database: Database, service: ConversationService, **arguments
) -> AsyncIterator[ConversationEvent]:
    # The session lives inside the generator so it stays open while streaming.
    async with database.session() as session:
        async with aclosing(service.ask_stream(session, **arguments)) as events:
            async for event in events:
                yield event


async def _server_sent_events(
    started: ConversationEvent, events: AsyncIterator[ConversationEvent]
) -> AsyncIterator[str]:
    try:
        if isinstance(started, QueryStarted):
            yield _sse(
                "start",
                {
                    "query_id": str(started.query_id),
                    "conversation_id": str(started.conversation_id),
                },
            )
        async for event in events:
            if isinstance(event, AnswerDelta):
                yield _sse("delta", {"text": event.text})
            elif isinstance(event, QueryFinished):
                yield _sse("done", query_response(event).model_dump(mode="json"))
    except ProviderError:
        yield _sse("error", {"detail": UNAVAILABLE})
    except Exception:
        logger.exception("Streamed query failed")
        yield _sse("error", {"detail": UNAVAILABLE})
    finally:
        await events.aclose()


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def query_response(finished: QueryFinished) -> QueryResponse:
    query = finished.query
    return QueryResponse(
        id=query.id,
        answer=query.answer,
        response_time_ms=query.response_time_ms,
        first_token_ms=query.first_token_ms,
        completed_at=query.completed_at,
        conversation_id=query.conversation_id,
        sources=[
            QuerySourceResponse(
                reference=source.reference, document=source.document, page=source.page
            )
            for source in finished.sources
        ],
    )
