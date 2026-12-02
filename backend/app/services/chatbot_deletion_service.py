import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.models import Chatbot, ChatbotDocument, Document

logger = logging.getLogger(__name__)


class ChatbotDeletionNotFoundError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ChatbotDeletion:
    storage_keys: tuple[str, ...]


class ChatbotDeletionService:
    def __init__(self, settings: Settings) -> None:
        self.storage_path = settings.document_storage_path.resolve()

    async def delete_chatbot(
        self,
        session: AsyncSession,
        chatbot_id: UUID,
    ) -> ChatbotDeletion:
        chatbot = await session.scalar(
            select(Chatbot).where(Chatbot.id == chatbot_id).with_for_update()
        )
        if chatbot is None:
            raise ChatbotDeletionNotFoundError

        # documents.chatbot_id cascades on delete, so documents uploaded by this
        # chatbot that other chatbots still use must move to a remaining chatbot
        # first. FOR UPDATE also blocks concurrent new associations to them.
        owned_documents = list(
            await session.scalars(
                select(Document)
                .where(Document.chatbot_id == chatbot_id)
                .order_by(Document.id)
                .with_for_update()
            )
        )
        successors = await self._find_successor_chatbots(
            session,
            chatbot_id=chatbot_id,
            document_ids=[document.id for document in owned_documents],
        )
        storage_keys: list[str] = []
        reassigned_at = datetime.now(UTC)
        for document in owned_documents:
            successor_id = successors.get(document.id)
            if successor_id is None:
                storage_keys.append(document.storage_key)
            else:
                document.chatbot_id = successor_id
                document.updated_at = reassigned_at
        await session.flush()

        await session.delete(chatbot)
        await session.flush()
        return ChatbotDeletion(storage_keys=tuple(storage_keys))

    async def _find_successor_chatbots(
        self,
        session: AsyncSession,
        *,
        chatbot_id: UUID,
        document_ids: list[UUID],
    ) -> dict[UUID, UUID]:
        if not document_ids:
            return {}
        rows = await session.execute(
            select(ChatbotDocument.document_id, ChatbotDocument.chatbot_id)
            .join(Chatbot, Chatbot.id == ChatbotDocument.chatbot_id)
            .where(
                ChatbotDocument.document_id.in_(document_ids),
                ChatbotDocument.chatbot_id != chatbot_id,
            )
            .order_by(Chatbot.created_at, Chatbot.id)
        )
        successors: dict[UUID, UUID] = {}
        for document_id, successor_id in rows:
            successors.setdefault(document_id, successor_id)
        return successors

    def clean_private_files(self, deletion: ChatbotDeletion) -> None:
        for storage_key in deletion.storage_keys:
            path = self._path_for_storage_key(storage_key)
            if path is None:
                logger.error(
                    "Ignored invalid private document storage key during cleanup"
                )
                continue
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logger.exception("Unable to remove an inaccessible private document")

    def _path_for_storage_key(self, storage_key: str) -> Path | None:
        filename = Path(storage_key).name
        if not filename or filename in {".", ".."}:
            return None
        path = (self.storage_path / filename).resolve()
        return path if path.parent == self.storage_path else None
