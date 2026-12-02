"""Widget origins managed from the panel (RF-50) and the runtime allow-list."""

import asyncio
import logging
from time import monotonic
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.origins import is_local_origin, normalize_origin
from app.database.session import Database
from app.models import WidgetOrigin

logger = logging.getLogger(__name__)


class InvalidWidgetOriginError(ValueError):
    pass


class InsecureWidgetOriginError(ValueError):
    """Production accepts only HTTPS origins, except local ones."""


class DuplicateWidgetOriginError(ValueError):
    pass


class FixedWidgetOriginError(ValueError):
    """The origin is already fixed in WIDGET_ALLOWED_ORIGINS."""


class WidgetOriginNotFoundError(LookupError):
    pass


def fixed_origins(settings: Settings) -> frozenset[str]:
    return frozenset(
        origin for origin in settings.widget_allowed_origins.split(",") if origin
    )


class WidgetOriginService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def list_origins(self, session: AsyncSession) -> list[WidgetOrigin]:
        result = await session.scalars(
            select(WidgetOrigin).order_by(WidgetOrigin.origin)
        )
        return list(result)

    async def add_origin(
        self,
        session: AsyncSession,
        *,
        origin: str,
        note: str | None,
        created_by: UUID,
    ) -> WidgetOrigin:
        try:
            normalized = normalize_origin(origin)
        except ValueError as exc:
            raise InvalidWidgetOriginError from exc
        if (
            self.settings.app_env == "production"
            and normalized.startswith("http://")
            and not is_local_origin(normalized)
        ):
            raise InsecureWidgetOriginError
        if normalized in fixed_origins(self.settings):
            raise FixedWidgetOriginError
        if await session.scalar(
            select(WidgetOrigin.id).where(WidgetOrigin.origin == normalized)
        ):
            raise DuplicateWidgetOriginError
        item = WidgetOrigin(
            id=uuid4(),
            origin=normalized,
            note=" ".join(note.split()) if note and note.strip() else None,
            created_by=created_by,
        )
        session.add(item)
        await session.flush()
        return item

    async def delete_origin(self, session: AsyncSession, origin_id: UUID) -> None:
        item = await session.get(WidgetOrigin, origin_id)
        if item is None:
            raise WidgetOriginNotFoundError
        await session.delete(item)
        await session.flush()


class WidgetOriginCache:
    """Fixed origins plus the managed ones, readable without awaiting.

    CORS checks origins synchronously, so the managed list is kept in memory.
    It is reloaded after every change in this process and, for other backend
    processes, at most every `ttl_seconds`.
    """

    def __init__(
        self,
        settings: Settings,
        database: Database | None,
        ttl_seconds: float = 30,
    ) -> None:
        self.settings = settings
        self.database = database
        self.ttl_seconds = ttl_seconds
        self._managed: frozenset[str] = frozenset()
        self._loaded_at: float | None = None
        self._lock = asyncio.Lock()

    def allows(self, origin: str) -> bool:
        # The fixed list is read from the live settings on every check.
        return origin in fixed_origins(self.settings) or origin in self._managed

    async def refresh(self) -> None:
        if self.database is None:
            return
        async with self._lock:
            async with self.database.session() as session:
                result = await session.scalars(select(WidgetOrigin.origin))
                self._managed = frozenset(result)
            self._loaded_at = monotonic()

    async def ensure_fresh(self) -> None:
        if self._loaded_at is None or monotonic() - self._loaded_at > self.ttl_seconds:
            try:
                await self.refresh()
            except Exception:
                # Keep serving the last known list; the fixed origins always apply.
                logger.warning("Widget origin refresh failed", exc_info=True)
