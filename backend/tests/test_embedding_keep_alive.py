"""Warm local embedding model for fast retrieval: RNF-17."""

import asyncio
import json

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.llm.provider import LlmProvider


def install_transport(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: original(transport=httpx.MockTransport(handler), **kw),
    )


def local_settings(**overrides):
    return Settings(
        _env_file=None,
        embedding_provider="ollama",
        embedding_model="embeddinggemma:300m",
        **overrides,
    )


@pytest.mark.parametrize(
    ("configured", "sent"),
    [("-1", -1), ("0", 0), ("30m", "30m"), ("3600", 3600), ("2h", "2h")],
)
def test_embedding_keep_alive_is_sent_in_ollama_format(monkeypatch, configured, sent):
    payloads = []

    def handler(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(200, json={"embeddings": [[0.1] * 768]})

    install_transport(monkeypatch, handler)
    provider = LlmProvider(local_settings(ollama_embedding_keep_alive=configured))
    asyncio.run(provider.embed("Ventas", task_type="RETRIEVAL_QUERY"))
    asyncio.run(provider.embed_documents(["Ventas 42"]))
    assert [payload["keep_alive"] for payload in payloads] == [sent, sent]


@pytest.mark.parametrize("value", ["", "-5", "10d", "abc", "05m"])
def test_invalid_keep_alive_is_rejected(value):
    with pytest.raises(ValidationError):
        local_settings(ollama_embedding_keep_alive=value)


def test_warm_up_loads_the_local_embedding_model(monkeypatch):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(200, json={"embeddings": [[0.1] * 768]})

    install_transport(monkeypatch, handler)
    asyncio.run(LlmProvider(local_settings()).warm_up_embeddings())
    assert calls == ["/api/embed"]


@pytest.mark.parametrize(
    "settings",
    [
        Settings(_env_file=None, embedding_provider="gemini"),
        local_settings(ollama_embedding_keep_alive="0"),
    ],
)
def test_warm_up_is_skipped_when_it_would_not_help(monkeypatch, settings):
    def handler(request):
        raise AssertionError("No request expected")

    install_transport(monkeypatch, handler)
    asyncio.run(LlmProvider(settings).warm_up_embeddings())
