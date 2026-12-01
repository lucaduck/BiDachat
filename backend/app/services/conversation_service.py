from collections.abc import AsyncIterator
from contextlib import aclosing
from dataclasses import dataclass
from datetime import UTC, datetime
from time import perf_counter
from uuid import UUID

import anyio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.llm.provider import LlmProvider
from app.models import Chatbot, LlmModel, Query
from app.services.citations import (
    CITATION_RULES,
    QuerySource,
    cited_sources,
    numbered_context,
)
from app.services.conversation_memory_service import ConversationMemoryService
from app.services.query_service import QueryService
from app.services.rag_knowledge_service import RagKnowledgeService

PRESENTATION_RULES = (
    "Presenta la respuesta en español con párrafos breves. Si enumeras "
    "elementos sin orden, usa viñetas; reserva la numeración para pasos. "
    "Resalta solo términos cortos en negrita. Evita tablas Markdown, "
    "HTML y símbolos decorativos."
)


@dataclass(frozen=True, slots=True)
class QueryStarted:
    query_id: UUID
    conversation_id: UUID


@dataclass(frozen=True, slots=True)
class AnswerDelta:
    text: str


@dataclass(frozen=True, slots=True)
class QueryFinished:
    query: Query
    sources: list[QuerySource]


ConversationEvent = QueryStarted | AnswerDelta | QueryFinished


class ConversationService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = LlmProvider(settings)
        self.knowledge = RagKnowledgeService(settings)
        self.queries = QueryService()
        self.memory = ConversationMemoryService(settings)

    async def ask(self, session: AsyncSession, **kwargs) -> QueryFinished:
        """Answer a question completely, for clients that do not stream."""
        async with aclosing(self.ask_stream(session, **kwargs)) as events:
            async for event in events:
                if isinstance(event, QueryFinished):
                    return event
        raise RuntimeError("The conversation ended without an answer")

    async def ask_stream(
        self,
        session: AsyncSession,
        *,
        chatbot_id: UUID,
        question: str,
        image: bytes | None,
        image_mime_type: str | None,
        page_context: str | None = None,
        conversation_id: UUID | None = None,
        origin: str | None = None,
        identity_hash: str | None = None,
    ) -> AsyncIterator[ConversationEvent]:
        """Answer a question, yielding the text as the model generates it (RF-46)."""
        query = await self.queries.start_query(
            session,
            chatbot_id=chatbot_id,
            question=question,
            has_image=image is not None,
        )
        conversation = await self.memory.resolve(
            session,
            chatbot_id=chatbot_id,
            requested_id=conversation_id,
            origin=origin,
            identity_hash=identity_hash,
        )
        query.conversation_id = conversation.id
        result = await session.execute(
            select(Chatbot.behavior_instructions, LlmModel.provider, LlmModel.model)
            .join(LlmModel, LlmModel.id == query.executed_llm_model_id)
            .where(Chatbot.id == chatbot_id)
        )
        instructions, provider, model = result.one()
        instructions = (
            f"{instructions.strip()}\n\n{PRESENTATION_RULES}\n\n{CITATION_RULES}"
        ).strip()
        query_id = query.id
        await session.commit()
        yield QueryStarted(query_id=query_id, conversation_id=conversation.id)

        retrieval_ms: int | None = None
        first_token_at: datetime | None = None
        try:
            history = await self.memory.recent_messages(
                session, conversation_id=conversation.id
            )
            retrieval_started = perf_counter()
            query_embedding = (
                await self.provider.embed(question, task_type="RETRIEVAL_QUERY")
                if (
                    self.settings.embedding_provider == "ollama"
                    or self.settings.gemini_api_key
                )
                else None
            )
            chunks = (
                await self.knowledge.retrieve_chunks(
                    session,
                    chatbot_id=chatbot_id,
                    embedding_model=self.settings.embedding_model,
                    embedding_dimensions=self.settings.embedding_dimensions,
                    query_embedding=query_embedding,
                    top_k=2 if provider == "ollama" else 5,
                )
                if query_embedding is not None
                else []
            )
            if query_embedding is not None:
                retrieval_ms = round((perf_counter() - retrieval_started) * 1000)

            parts: list[str] = []
            async for text in self.provider.answer_stream(
                provider=provider,
                model=model,
                question=question.strip(),
                instructions=instructions,
                context=numbered_context(chunks),
                page_context=page_context or "",
                conversation_history=history,
                image=image,
                image_mime_type=image_mime_type,
            ):
                if first_token_at is None and text.strip():
                    first_token_at = datetime.now(UTC)
                parts.append(text)
                yield AnswerDelta(text)

            answer = "".join(parts)
            completed = await self.queries.complete_query(
                session,
                query_id=query_id,
                answer=answer,
                first_token_at=first_token_at,
                retrieval_ms=retrieval_ms,
            )
            await self.memory.save_successful_turn(
                session, conversation_id=conversation.id, query=completed
            )
            await session.commit()
        except BaseException as exc:
            # Also covers a visitor closing the widget mid-answer: the query must
            # not stay "processing", so the cleanup survives the cancellation.
            with anyio.CancelScope(shield=True):
                await session.rollback()
                await self.queries.fail_query(
                    session,
                    query_id=query_id,
                    error_code=(
                        "provider_error"
                        if isinstance(exc, Exception)
                        else "client_disconnected"
                    ),
                    completed_at=datetime.now(UTC),
                    first_token_at=first_token_at,
                    retrieval_ms=retrieval_ms,
                )
                await session.commit()
            raise
        yield QueryFinished(query=completed, sources=cited_sources(answer, chunks))
