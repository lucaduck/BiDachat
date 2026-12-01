"""Readers for streamed LLM responses (RF-46).

Providers send either Server-Sent Events (OpenAI-compatible APIs, Gemini) or
newline-delimited JSON (Ollama). These helpers turn the raw stream into text
deltas and reject incomplete or unexpected responses.
"""

import json
from collections.abc import AsyncIterator

import httpx

from app.llm.errors import ProviderError


async def iter_sse_json(response: httpx.Response) -> AsyncIterator[dict]:
    """Yield the JSON object of each ``data:`` line until ``[DONE]``."""
    async for line in response.aiter_lines():
        if not line.startswith("data:"):
            continue  # Blank separators, comments and event names.
        data = line[5:].strip()
        if not data:
            continue
        if data == "[DONE]":
            return
        event = json.loads(data)
        if not isinstance(event, dict):
            raise ValueError("Stream event is not an object")
        yield event


async def iter_ndjson(response: httpx.Response) -> AsyncIterator[dict]:
    async for line in response.aiter_lines():
        if not line.strip():
            continue
        event = json.loads(line)
        if not isinstance(event, dict):
            raise ValueError("Stream event is not an object")
        yield event


async def chat_completion_deltas(
    events: AsyncIterator[dict], expected_models: set[str] | None = None
) -> AsyncIterator[str]:
    """Read an OpenAI-compatible ``chat/completions`` stream."""
    finished = False
    async for event in events:
        if "error" in event:
            raise ProviderError("Provider reported a streaming error")
        model = event.get("model")
        if expected_models is not None and model and model not in expected_models:
            raise ProviderError("Unexpected model in stream")
        for choice in event.get("choices") or []:
            delta = choice.get("delta") or {}
            if delta.get("refusal"):
                raise ProviderError("Provider refused the request")
            text = delta.get("content")
            if text:
                yield text
            reason = choice.get("finish_reason")
            if reason:
                if reason != "stop":
                    raise ProviderError("Incomplete streamed answer")
                finished = True
    if not finished:
        raise ProviderError("Stream ended before the answer finished")


async def responses_deltas(
    events: AsyncIterator[dict], expected_models: set[str] | None = None
) -> AsyncIterator[str]:
    """Read an OpenAI ``/v1/responses`` stream."""
    completed = False
    async for event in events:
        kind = event.get("type")
        if kind == "response.output_text.delta":
            text = event.get("delta")
            if text:
                yield text
        elif kind == "response.completed":
            response = event.get("response") or {}
            model = response.get("model")
            if expected_models is not None and model not in expected_models:
                raise ProviderError("Unexpected model in stream")
            if response.get("status") != "completed":
                raise ProviderError("Incomplete streamed answer")
            completed = True
        elif kind in {"response.failed", "response.incomplete", "error"}:
            raise ProviderError("Provider reported a streaming error")
    if not completed:
        raise ProviderError("Stream ended before the answer finished")


async def gemini_deltas(events: AsyncIterator[dict]) -> AsyncIterator[str]:
    """Read a Gemini ``streamGenerateContent?alt=sse`` stream."""
    finished = False
    async for event in events:
        if "error" in event:
            raise ProviderError("Provider reported a streaming error")
        for candidate in event.get("candidates") or []:
            for part in (candidate.get("content") or {}).get("parts") or []:
                text = part.get("text")
                if text:
                    yield text
            reason = candidate.get("finishReason")
            if reason:
                if reason != "STOP":
                    raise ProviderError("Incomplete streamed answer")
                finished = True
    if not finished:
        raise ProviderError("Stream ended before the answer finished")


async def ollama_deltas(events: AsyncIterator[dict]) -> AsyncIterator[str]:
    finished = False
    async for event in events:
        if event.get("error"):
            raise ProviderError("Provider reported a streaming error")
        text = (event.get("message") or {}).get("content")
        if text:
            yield text
        if event.get("done"):
            finished = True
            break
    if not finished:
        raise ProviderError("Stream ended before the answer finished")


async def require_text(deltas: AsyncIterator[str]) -> AsyncIterator[str]:
    """Pass deltas through and fail if the whole answer was blank."""
    produced = False
    async for text in deltas:
        if text.strip():
            produced = True
        yield text
    if not produced:
        raise ProviderError("Empty streamed answer")
