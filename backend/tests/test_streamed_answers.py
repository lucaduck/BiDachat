"""Streamed answers and cited sources: RF-46, RF-47, RNF-16, RNF-17, RNF-21."""

import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_database
from app.api.queries import _requests
from app.core.config import Settings
from app.llm.errors import ProviderError
from app.llm.external_gateway import ExternalGateway
from app.llm.provider import LlmProvider
from app.main import create_app
from app.services.citations import cited_sources, numbered_context, strip_citations
from app.services.conversation_service import (
    AnswerDelta,
    ConversationService,
    QueryFinished,
    QueryStarted,
)
from tests.conversation_fakes import fake_database

KEY = "sk-" + "gateway-test-key-" * 3
ORIGIN = "https://dashboard.example"


def install_transport(monkeypatch, handler):
    client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: client(transport=httpx.MockTransport(handler), **kwargs),
    )


def sse_body(*events) -> bytes:
    lines = [f"data: {json.dumps(event)}\n\n" for event in events]
    return ("".join(lines) + "data: [DONE]\n\n").encode()


async def collect(stream) -> list[str]:
    return [text async for text in stream]


def chunk(document_name, content="dato", page=None):
    return SimpleNamespace(
        content=content, document_name=document_name, page_number=page
    )


# --- Provider streams -------------------------------------------------------


def vertex_settings():
    return Settings(
        _env_file=None,
        external_ai_gateway_providers="vertex",
        litellm_master_key=KEY,
        vertex_enabled=True,
        vertex_project="demo",
        vertex_model="gemini-test",
        vertex_models="gemini-test",
    )


def test_gateway_streams_chat_deltas_in_order(monkeypatch):
    def respond(request):
        payload = json.loads(request.content)
        assert payload["stream"] is True
        assert payload["model"] == "vertex/gemini-test"
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=sse_body(
                {
                    "model": "vertex/gemini-test",
                    "choices": [{"delta": {"content": "El "}}],
                },
                {
                    "model": "vertex/gemini-test",
                    "choices": [{"delta": {"content": "total es 42 [1]."}}],
                },
                {
                    "model": "vertex/gemini-test",
                    "choices": [{"delta": {}, "finish_reason": "stop"}],
                },
            ),
        )

    install_transport(monkeypatch, respond)
    parts = asyncio.run(
        collect(
            ExternalGateway(vertex_settings()).answer_stream(
                provider="vertex",
                model="gemini-test",
                prompt="¿Total?",
                instructions="",
                image=None,
                image_mime_type=None,
            )
        )
    )
    assert parts == ["El ", "total es 42 [1]."]


@pytest.mark.parametrize(
    "events",
    [
        # Cut before the model finished.
        (
            {
                "model": "vertex/gemini-test",
                "choices": [{"delta": {"content": "Parcial"}}],
            },
        ),
        # Stopped by the token limit.
        (
            {
                "model": "vertex/gemini-test",
                "choices": [
                    {"delta": {"content": "Parcial"}, "finish_reason": "length"}
                ],
            },
        ),
        # A different model answered.
        (
            {
                "model": "vertex/otro",
                "choices": [{"delta": {"content": "x"}, "finish_reason": "stop"}],
            },
        ),
    ],
)
def test_gateway_stream_rejects_incomplete_answers(monkeypatch, events):
    install_transport(
        monkeypatch,
        lambda request: httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=sse_body(*events),
        ),
    )
    with pytest.raises(ProviderError):
        asyncio.run(
            collect(
                ExternalGateway(vertex_settings()).answer_stream(
                    provider="vertex",
                    model="gemini-test",
                    prompt="¿Total?",
                    instructions="",
                    image=None,
                    image_mime_type=None,
                )
            )
        )


def test_ollama_streams_ndjson(monkeypatch):
    def respond(request):
        if request.url.path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion"]})
        payload = json.loads(request.content)
        assert payload["stream"] is True
        lines = [
            {"message": {"content": "Hola"}, "done": False},
            {"message": {"content": " mundo"}, "done": False},
            {"message": {"content": ""}, "done": True},
        ]
        return httpx.Response(
            200, content="\n".join(json.dumps(line) for line in lines).encode()
        )

    install_transport(monkeypatch, respond)
    provider = LlmProvider(Settings(_env_file=None, embedding_provider="ollama"))
    parts = asyncio.run(
        collect(
            provider.answer_stream(
                provider="ollama",
                model="qwen3:1.7b",
                question="Hola",
                instructions="",
                context="",
                image=None,
                image_mime_type=None,
            )
        )
    )
    assert parts == ["Hola", " mundo"]


def test_blank_stream_is_an_error(monkeypatch):
    def respond(request):
        if request.url.path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion"]})
        return httpx.Response(
            200, content=b'{"message": {"content": " "}, "done": true}'
        )

    install_transport(monkeypatch, respond)
    provider = LlmProvider(Settings(_env_file=None, embedding_provider="ollama"))
    with pytest.raises(ProviderError):
        asyncio.run(
            collect(
                provider.answer_stream(
                    provider="ollama",
                    model="qwen3:1.7b",
                    question="Hola",
                    instructions="",
                    context="",
                    image=None,
                    image_mime_type=None,
                )
            )
        )


# --- Citations (RF-47) -------------------------------------------------------


def test_context_is_numbered_with_document_and_page():
    context = numbered_context([chunk("ventas.pdf", "Total 42", 3), chunk("notas.txt")])
    assert context == (
        "[1] Documento: ventas.pdf, página 3\nTotal 42\n\n"
        "[2] Documento: notas.txt\ndato"
    )


def test_only_existing_cited_fragments_become_sources():
    chunks = [chunk("ventas.pdf", page=3), chunk("notas.txt"), chunk("otro.csv")]
    answer = "Ventas 42 [1]. Crecen [1, 2]. Inventado [7]. Enlace [3](https://x.test)."
    sources = cited_sources(answer, chunks)
    assert [(s.reference, s.document, s.page) for s in sources] == [
        (1, "ventas.pdf", 3),
        (2, "notas.txt", None),
    ]


def test_answer_without_evidence_has_no_sources():
    assert cited_sources("Los documentos no contienen ese dato.", [chunk("a")]) == []


def test_citations_are_removed_before_saving_memory():
    assert strip_citations("Ventas 42 [1]. Crecen [1, 2].") == "Ventas 42. Crecen."


# --- Conversation service: timings and failures (RNF-16, RNF-17) -------------


def conversation_service(answer_stream):
    service = ConversationService(Settings(_env_file=None, embedding_provider="ollama"))
    conversation_id = uuid4()
    service.memory.resolve = AsyncMock(return_value=SimpleNamespace(id=conversation_id))
    service.memory.recent_messages = AsyncMock(return_value=[])
    service.memory.save_successful_turn = AsyncMock()
    service.queries.start_query = AsyncMock(
        return_value=SimpleNamespace(id=uuid4(), executed_llm_model_id=uuid4())
    )
    service.queries.complete_query = AsyncMock(
        return_value=SimpleNamespace(answer="Total 42 [1].")
    )
    service.queries.fail_query = AsyncMock()
    service.provider.embed = AsyncMock(return_value=[0.1] * 768)
    service.provider.answer_stream = answer_stream
    service.knowledge.retrieve_chunks = AsyncMock(
        return_value=[chunk("ventas.pdf", "Total 42", 1)]
    )
    session = SimpleNamespace(
        execute=AsyncMock(
            return_value=SimpleNamespace(one=lambda: ("", "vertex", "gemini-test"))
        ),
        commit=AsyncMock(),
        rollback=AsyncMock(),
    )
    return service, session


async def run_stream(service, session):
    return [
        event
        async for event in service.ask_stream(
            session,
            chatbot_id=uuid4(),
            question="¿Total?",
            image=None,
            image_mime_type=None,
        )
    ]


def test_stream_yields_deltas_then_cited_sources():
    async def answer_stream(**kwargs):
        assert "[1] Documento: ventas.pdf, página 1" in kwargs["context"]
        assert "[1] o [1, 2]" in kwargs["instructions"]
        yield "Total 42 "
        yield "[1]."

    service, session = conversation_service(answer_stream)
    events = asyncio.run(run_stream(service, session))

    assert isinstance(events[0], QueryStarted)
    assert [e.text for e in events if isinstance(e, AnswerDelta)] == [
        "Total 42 ",
        "[1].",
    ]
    finished = events[-1]
    assert isinstance(finished, QueryFinished)
    assert [(s.reference, s.document) for s in finished.sources] == [(1, "ventas.pdf")]
    stored = service.queries.complete_query.await_args.kwargs
    assert stored["answer"] == "Total 42 [1]."
    assert stored["first_token_at"] is not None
    assert stored["retrieval_ms"] >= 0


def test_provider_failure_mid_stream_marks_query_failed_with_timings():
    async def answer_stream(**kwargs):
        yield "Parcial"
        raise ProviderError("cut")

    service, session = conversation_service(answer_stream)
    with pytest.raises(ProviderError):
        asyncio.run(run_stream(service, session))

    failed = service.queries.fail_query.await_args.kwargs
    assert failed["error_code"] == "provider_error"
    assert failed["first_token_at"] is not None
    assert failed["retrieval_ms"] is not None
    service.queries.complete_query.assert_not_awaited()


def test_visitor_leaving_mid_answer_does_not_leave_query_processing():
    async def answer_stream(**kwargs):
        yield "Uno"
        yield "Dos"

    service, session = conversation_service(answer_stream)

    async def leave_early():
        stream = service.ask_stream(
            session,
            chatbot_id=uuid4(),
            question="¿Total?",
            image=None,
            image_mime_type=None,
        )
        await anext(stream)  # start
        await anext(stream)  # first delta
        await stream.aclose()

    asyncio.run(leave_early())
    failed = service.queries.fail_query.await_args.kwargs
    assert failed["error_code"] == "client_disconnected"


# --- Endpoint: Server-Sent Events and JSON (RF-46, RF-47) --------------------


def endpoint_app(monkeypatch, events):
    _requests.clear()
    app = create_app(
        Settings(_env_file=None, database_url=None, widget_allowed_origins=ORIGIN)
    )

    async def ask_stream(self, session, **kwargs):
        for event in events:
            if isinstance(event, Exception):
                raise event
            yield event

    app.dependency_overrides[get_database] = fake_database()
    monkeypatch.setattr(ConversationService, "ask_stream", ask_stream)
    return app


def finished_event():
    query = SimpleNamespace(
        id=uuid4(),
        answer="Total 42 [1].",
        response_time_ms=900,
        first_token_ms=300,
        completed_at=datetime.now(UTC),
        conversation_id=uuid4(),
    )
    source = SimpleNamespace(reference=1, document="ventas.pdf", page=3)
    return QueryFinished(query=query, sources=[source])


def parse_sse(text: str) -> list[tuple[str, dict]]:
    events = []
    for block in text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((lines["event"], json.loads(lines["data"])))
    return events


def test_endpoint_streams_server_sent_events(monkeypatch):
    started = QueryStarted(query_id=uuid4(), conversation_id=uuid4())
    app = endpoint_app(
        monkeypatch,
        [started, AnswerDelta("Total 42 "), AnswerDelta("[1]."), finished_event()],
    )
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/chatbots/{uuid4()}/queries",
            headers={"Origin": ORIGIN, "Accept": "text/event-stream"},
            json={"question": "¿Total?"},
        )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["x-accel-buffering"] == "no"
    events = parse_sse(response.text)
    assert [name for name, _ in events] == ["start", "delta", "delta", "done"]
    assert events[0][1]["conversation_id"] == str(started.conversation_id)
    done = events[-1][1]
    assert done["first_token_ms"] == 300
    assert done["sources"] == [{"reference": 1, "document": "ventas.pdf", "page": 3}]


def test_endpoint_reports_stream_failure_as_error_event(monkeypatch):
    started = QueryStarted(query_id=uuid4(), conversation_id=uuid4())
    app = endpoint_app(
        monkeypatch, [started, AnswerDelta("Parcial"), ProviderError("cut")]
    )
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/chatbots/{uuid4()}/queries",
            headers={"Origin": ORIGIN, "Accept": "text/event-stream"},
            json={"question": "¿Total?"},
        )
    events = parse_sse(response.text)
    assert [name for name, _ in events] == ["start", "delta", "error"]
    assert "cut" not in response.text


def test_endpoint_json_includes_sources(monkeypatch):
    started = QueryStarted(query_id=uuid4(), conversation_id=uuid4())
    app = endpoint_app(monkeypatch, [started, AnswerDelta("x"), finished_event()])
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/chatbots/{uuid4()}/queries",
            headers={"Origin": ORIGIN},
            json={"question": "¿Total?"},
        )
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Total 42 [1]."
    assert body["sources"] == [{"reference": 1, "document": "ventas.pdf", "page": 3}]


def test_endpoint_json_provider_failure_is_503(monkeypatch):
    started = QueryStarted(query_id=uuid4(), conversation_id=uuid4())
    app = endpoint_app(monkeypatch, [started, ProviderError("cut")])
    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/chatbots/{uuid4()}/queries",
            headers={"Origin": ORIGIN},
            json={"question": "¿Total?"},
        )
    assert response.status_code == 503
