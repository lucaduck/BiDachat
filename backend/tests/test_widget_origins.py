"""Widget origins managed from the panel: RF-50 and RS-10."""

import asyncio
import sys
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

from app.core.config import Settings
from app.core.origins import normalize_origin
from app.core.security import hash_password
from app.main import create_app
from app.models import User, WidgetOrigin
from app.models.user import ADMINISTRATOR, TECHNICIAN
from app.services.widget_origin_service import (
    FixedWidgetOriginError,
    InsecureWidgetOriginError,
    InvalidWidgetOriginError,
    WidgetOriginService,
)

JWT_SECRET = "widget-origins-secret-with-at-least-32-bytes"
FIXED = "http://127.0.0.1:3000"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://Dashboard.Example.org/", "https://dashboard.example.org"),
        ("https://example.org:443", "https://example.org"),
        ("http://localhost:4173", "http://localhost:4173"),
    ],
)
def test_origins_are_normalized(raw, expected):
    assert normalize_origin(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["example.org", "https://*.example.org", "https://example.org/path", "ftp://x.org"],
)
def test_service_rejects_anything_but_an_exact_origin(raw):
    service = WidgetOriginService(Settings(_env_file=None))
    with pytest.raises(InvalidWidgetOriginError):
        asyncio.run(service.add_origin(None, origin=raw, note=None, created_by=uuid4()))


def test_production_requires_https_except_local_origins():
    service = WidgetOriginService(
        Settings(_env_file=None, app_env="production", jwt_secret_key=JWT_SECRET)
    )
    with pytest.raises(InsecureWidgetOriginError):
        asyncio.run(
            service.add_origin(
                None,
                origin="http://dashboard.example.org",
                note=None,
                created_by=uuid4(),
            )
        )


def test_fixed_origins_cannot_be_added_again():
    service = WidgetOriginService(
        Settings(_env_file=None, widget_allowed_origins=FIXED)
    )
    with pytest.raises(FixedWidgetOriginError):
        asyncio.run(
            service.add_origin(None, origin=FIXED, note=None, created_by=uuid4())
        )


def test_cors_allows_fixed_origins_without_a_database():
    application = create_app(
        Settings(_env_file=None, app_env="test", widget_allowed_origins=FIXED)
    )
    with TestClient(application) as client:
        allowed = client.options(
            "/api/v1/chatbots/x/queries",
            headers={"Origin": FIXED, "Access-Control-Request-Method": "POST"},
        )
        denied = client.options(
            "/api/v1/chatbots/x/queries",
            headers={
                "Origin": "https://other.example.org",
                "Access-Control-Request-Method": "POST",
            },
        )
    assert allowed.headers.get("access-control-allow-origin") == FIXED
    assert "access-control-allow-origin" not in denied.headers


@pytest.mark.integration
def test_administrators_manage_origins_with_immediate_effect():
    settings = Settings(jwt_secret_key=JWT_SECRET, widget_allowed_origins=FIXED)
    if settings.database_url is None:
        pytest.skip("DATABASE_URL is not configured")
    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        runner.run(_exercise_origins(settings))


async def _exercise_origins(settings: Settings) -> None:
    application = create_app(settings)
    tag = uuid4().hex[:8]
    site = f"https://dashboard-{tag}.example.org"
    accounts = {
        ADMINISTRATOR: (uuid4(), f"origins-admin-{tag}@bidachat.test"),
        TECHNICIAN: (uuid4(), f"origins-tech-{tag}@bidachat.test"),
    }
    async with application.router.lifespan_context(application):
        database = application.state.database
        try:
            async with database.session() as session:
                for role, (user_id, email) in accounts.items():
                    session.add(
                        User(
                            id=user_id,
                            full_name="QA account",
                            email=email,
                            password_hash=hash_password("origins password"),
                            role=role,
                        )
                    )
                await session.commit()

            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://testserver"
            ) as client:

                async def headers(role):
                    login = await client.post(
                        "/api/v1/auth/login",
                        json={
                            "email": accounts[role][1],
                            "password": "origins password",
                        },
                    )
                    return {"Authorization": f"Bearer {login.json()['access_token']}"}

                admin, technician = (
                    await headers(ADMINISTRATOR),
                    await headers(TECHNICIAN),
                )
                query = f"/api/v1/chatbots/{uuid4()}/queries"

                async def ask(origin):
                    return await client.post(
                        query, json={"question": "Hola"}, headers={"Origin": origin}
                    )

                # Before: the site is not authorized.
                assert (await ask(site)).status_code == 403

                denied = await client.post(
                    "/api/v1/widget-origins", headers=technician, json={"origin": site}
                )
                assert denied.status_code == 403
                assert (
                    await client.post(
                        "/api/v1/widget-origins",
                        headers=admin,
                        json={"origin": "dashboard.example.org"},
                    )
                ).status_code == 422
                assert (
                    await client.post(
                        "/api/v1/widget-origins", headers=admin, json={"origin": FIXED}
                    )
                ).status_code == 409

                created = await client.post(
                    "/api/v1/widget-origins",
                    headers=admin,
                    json={"origin": f"{site.upper()}/", "note": "  Dashboard   QA "},
                )
                assert created.status_code == 201
                item = created.json()
                assert item["origin"] == site
                assert item["note"] == "Dashboard QA"
                assert (
                    await client.post(
                        "/api/v1/widget-origins", headers=admin, json={"origin": site}
                    )
                ).status_code == 409

                # Effective at once, with no restart: the origin check now passes
                # (the unknown chatbot answers 404) and CORS allows the site.
                assert (await ask(site)).status_code == 404
                preflight = await client.options(
                    query,
                    headers={"Origin": site, "Access-Control-Request-Method": "POST"},
                )
                assert preflight.headers.get("access-control-allow-origin") == site
                listed = await client.get("/api/v1/widget-origins", headers=technician)
                assert any(entry["origin"] == site for entry in listed.json())

                removed = await client.delete(
                    f"/api/v1/widget-origins/{item['id']}", headers=admin
                )
                assert removed.status_code == 204
                assert (await ask(site)).status_code == 403
        finally:
            async with database.session() as session:
                await session.execute(
                    delete(WidgetOrigin).where(WidgetOrigin.origin == site)
                )
                for user_id, _ in accounts.values():
                    user = await session.get(User, user_id)
                    if user is not None:
                        await session.delete(user)
                await session.commit()
