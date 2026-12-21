import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import router
from app.core.config import Settings, get_settings
from app.database.session import Database
from app.llm.provider import LlmProvider
from app.services.conversation_cleanup_service import run_conversation_cleanup
from app.services.widget_origin_service import WidgetOriginCache

logger = logging.getLogger(__name__)


async def _warm_up_embeddings(settings: Settings) -> None:
    try:
        await LlmProvider(settings).warm_up_embeddings()
    except Exception:
        # The first question will load the model instead; never block startup.
        logger.warning("Embedding model warm-up failed", exc_info=True)


class WidgetCORSMiddleware(CORSMiddleware):
    """CORS whose allowed origins can change at runtime (RF-50)."""

    def __init__(self, app, *, origin_allowed: Callable[[str], bool], **kwargs) -> None:
        super().__init__(app, allow_origins=(), **kwargs)
        self._origin_allowed = origin_allowed

    def is_allowed_origin(self, origin: str) -> bool:
        return self._origin_allowed(origin)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else get_settings()
    docs_enabled = settings.app_env != "production"

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        if settings.database_url is not None or settings.app_env == "production":
            settings.get_jwt_secret_key()
        database = getattr(application.state, "database", None)
        widget_origins = application.state.widget_origins
        widget_origins.database = database
        await widget_origins.ensure_fresh()
        cleanup_task = (
            asyncio.create_task(run_conversation_cleanup(database, settings))
            if database is not None and settings.app_env != "test"
            else None
        )
        warm_up_task = (
            asyncio.create_task(_warm_up_embeddings(settings))
            if database is not None and settings.app_env != "test"
            else None
        )
        try:
            yield
        finally:
            for task in (cleanup_task, warm_up_task):
                if task is not None:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
            if database is not None:
                await database.dispose()

    application = FastAPI(
        title="BIDACHAT API",
        version="0.1.0",
        debug=False,
        docs_url="/api/v1/docs" if docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/v1/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
    )
    application.state.settings = settings
    if settings.database_url is not None:
        application.state.database = Database.from_settings(settings)
    # Fixed origins plus the ones managed from the panel (RF-50, RS-10).
    widget_origins = WidgetOriginCache(
        settings, getattr(application.state, "database", None)
    )
    application.state.widget_origins = widget_origins
    application.add_middleware(
        WidgetCORSMiddleware,
        origin_allowed=widget_origins.allows,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    application.include_router(router, prefix="/api/v1")

    @application.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled API error", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content={"detail": "Ocurrió un error interno al procesar la solicitud."},
        )

    return application


app = create_app()
