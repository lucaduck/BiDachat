"""Test doubles for the public query endpoint after RF-46 (streamed answers)."""

from contextlib import asynccontextmanager
from uuid import uuid4

from app.services.conversation_service import QueryFinished, QueryStarted


class FakeDatabase:
    """Stands in for ``get_database``; the endpoint opens its own session."""

    def __init__(self, calls: list | None = None) -> None:
        self.calls = calls

    @asynccontextmanager
    async def session(self):
        if self.calls is not None:
            self.calls.append("database")
        yield object()


def fake_database(calls: list | None = None):
    return lambda: FakeDatabase(calls)


def streamed(fake_ask, sources=None):
    """Turn a fake ``ask`` that returns a query into a fake ``ask_stream``."""

    async def ask_stream(self, session, **kwargs):
        query = await fake_ask(self, session, **kwargs)
        for name in ("first_token_ms", "conversation_id"):
            if not hasattr(query, name):
                setattr(query, name, None)
        yield QueryStarted(
            query_id=query.id, conversation_id=query.conversation_id or uuid4()
        )
        yield QueryFinished(query=query, sources=list(sources or []))

    return ask_stream
