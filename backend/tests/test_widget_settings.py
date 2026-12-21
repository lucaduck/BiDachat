"""Public widget appearance loaded at start-up: RF-51 and CA-UC05-05."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_database_session
from app.api.widget_settings import _requests
from app.core.config import Settings
from app.main import create_app
from app.services.chatbot_service import ChatbotNotFoundError, ChatbotService

DASHBOARD = "https://dashboard.example"


@pytest.fixture
def client(monkeypatch):
    _requests.clear()
    app = create_app(Settings(database_url=None, widget_allowed_origins=DASHBOARD))

    async def fake_session():
        yield object()

    app.dependency_overrides[get_database_session] = fake_session
    calls = []

    async def fake_get_chatbot(self, session, chatbot_id):
        calls.append(chatbot_id)
        if chatbot_id == missing_id:
            raise ChatbotNotFoundError
        chatbot = SimpleNamespace(
            name="Ventas",
            behavior_instructions="secreto interno",
            widget_settings={
                "primary_color": "#135bec",
                "icon": "chart",
                "welcome_message": "Consulta el panel",
            },
        )
        return SimpleNamespace(chatbot=chatbot, llm_model=object())

    missing_id = uuid4()
    monkeypatch.setattr(ChatbotService, "get_chatbot", fake_get_chatbot)
    with TestClient(app) as test_client:
        yield test_client, calls, missing_id


def test_allowed_origin_receives_current_appearance_only(client):
    test_client, _, _ = client
    response = test_client.get(
        f"/api/v1/chatbots/{uuid4()}/widget-settings", headers={"Origin": DASHBOARD}
    )
    assert response.status_code == 200
    assert response.json() == {
        "title": "Ventas",
        "primary_color": "#135bec",
        "icon": "chart",
        "welcome_message": "Consulta el panel",
    }
    assert response.headers["access-control-allow-origin"] == DASHBOARD
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("headers", [{}, {"Origin": "https://other.example"}])
def test_unauthorized_origin_is_rejected_before_reading_data(client, headers):
    test_client, calls, _ = client
    response = test_client.get(
        f"/api/v1/chatbots/{uuid4()}/widget-settings", headers=headers
    )
    assert response.status_code == 403
    assert calls == []


def test_unknown_chatbot_returns_not_found(client):
    test_client, _, missing_id = client
    response = test_client.get(
        f"/api/v1/chatbots/{missing_id}/widget-settings", headers={"Origin": DASHBOARD}
    )
    assert response.status_code == 404


def test_repeated_loads_are_limited(client):
    test_client, _, _ = client
    chatbot_id = uuid4()
    statuses = [
        test_client.get(
            f"/api/v1/chatbots/{chatbot_id}/widget-settings",
            headers={"Origin": DASHBOARD},
        ).status_code
        for _ in range(61)
    ]
    assert statuses[:60] == [200] * 60
    assert statuses[60] == 429
