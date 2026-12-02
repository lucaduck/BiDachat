import asyncio
import sys
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.security import hash_password
from app.main import create_app
from app.models import User
from app.models.user import ADMINISTRATOR

JWT_SECRET = "users-api-secret-with-at-least-thirty-two-characters"


@pytest.mark.integration
def test_users_api_creates_lists_updates_and_never_exposes_secrets():
    settings = Settings(jwt_secret_key=JWT_SECRET)
    if settings.database_url is None:
        pytest.skip("DATABASE_URL is not configured")
    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        runner.run(_exercise_users_api(settings))


async def _exercise_users_api(settings: Settings) -> None:
    application = create_app(settings)
    creator_id = uuid4()
    created_id = None
    creator_email = f"users-api-{creator_id}@bidachat.test"
    async with application.router.lifespan_context(application):
        database = application.state.database
        try:
            async with database.session() as session:
                session.add(
                    User(
                        full_name="QA account",
                        id=creator_id,
                        email=creator_email,
                        password_hash=hash_password("creator password"),
                        role=ADMINISTRATOR,
                    )
                )
                await session.commit()

            async with AsyncClient(
                transport=ASGITransport(app=application),
                base_url="http://testserver",
            ) as client:
                login = await client.post(
                    "/api/v1/auth/login",
                    json={"email": creator_email, "password": "creator password"},
                )
                assert login.json()["role"] == "administrator"
                token = login.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}

                created = await client.post(
                    "/api/v1/users",
                    headers=headers,
                    json={
                        "full_name": "  Second   Account ",
                        "email": f"SECOND-{creator_id}@BIDACHAT.TEST",
                        "password": "second password",
                    },
                )
                assert created.status_code == 201
                payload = created.json()
                created_id = payload["id"]
                assert payload["created_by"] == str(creator_id)
                assert payload["email"] == f"second-{creator_id}@bidachat.test"
                assert payload["role"] == "technician"
                assert payload["full_name"] == "Second Account"
                today = datetime.now(UTC).date()
                assert payload["registered_on"] == today.isoformat()
                assert payload["access_ends_on"] is None
                assert payload["access_expired"] is False
                assert "password" not in payload
                assert "password_hash" not in payload

                duplicate = await client.post(
                    "/api/v1/users",
                    headers=headers,
                    json={
                        "full_name": "Duplicate",
                        "email": payload["email"],
                        "password": "other",
                    },
                )
                assert duplicate.status_code == 409
                listed = await client.get("/api/v1/users", headers=headers)
                assert listed.status_code == 200
                assert any(item["id"] == created_id for item in listed.json())

                # A technician uses the panel but cannot manage accounts (RS-15).
                technician_login = await client.post(
                    "/api/v1/auth/login",
                    json={"email": payload["email"], "password": "second password"},
                )
                assert technician_login.json()["role"] == "technician"
                technician = {
                    "Authorization": f"Bearer {technician_login.json()['access_token']}"
                }
                assert (
                    await client.get("/api/v1/chatbots", headers=technician)
                ).status_code == 200
                for method, path in (
                    ("GET", "/api/v1/users"),
                    ("GET", f"/api/v1/users/{creator_id}"),
                    ("POST", "/api/v1/users"),
                    ("PUT", f"/api/v1/users/{creator_id}"),
                ):
                    denied = await client.request(
                        method,
                        path,
                        headers=technician,
                        json={"email": "x@bidachat.test", "password": "x"},
                    )
                    assert denied.status_code == 403, (method, path)

                # Changing the profile revokes the sessions of that account.
                promoted = await client.put(
                    f"/api/v1/users/{created_id}",
                    headers=headers,
                    json={"role": "administrator"},
                )
                assert promoted.status_code == 200
                assert promoted.json()["role"] == "administrator"
                revoked = await client.get("/api/v1/chatbots", headers=technician)
                assert revoked.status_code == 401

                # An end date before the registration date is rejected (RF-48).
                yesterday = (today - timedelta(days=1)).isoformat()
                backwards = await client.put(
                    f"/api/v1/users/{created_id}",
                    headers=headers,
                    json={"access_ends_on": yesterday},
                )
                assert backwards.status_code == 422

                # An expired account keeps its data but cannot sign in (RF-49).
                fresh = await client.post(
                    "/api/v1/auth/login",
                    json={"email": payload["email"], "password": "second password"},
                )
                fresh_headers = {
                    "Authorization": f"Bearer {fresh.json()['access_token']}"
                }
                expired = await client.put(
                    f"/api/v1/users/{created_id}",
                    headers=headers,
                    json={"registered_on": "2026-01-01", "access_ends_on": yesterday},
                )
                assert expired.status_code == 200
                assert expired.json()["access_expired"] is True
                denied_login = await client.post(
                    "/api/v1/auth/login",
                    json={"email": payload["email"], "password": "second password"},
                )
                assert denied_login.status_code == 401
                open_session = await client.get(
                    "/api/v1/chatbots", headers=fresh_headers
                )
                assert open_session.status_code == 401
                reopened = await client.put(
                    f"/api/v1/users/{created_id}",
                    headers=headers,
                    json={"access_ends_on": None},
                )
                assert reopened.json()["access_ends_on"] is None
                assert reopened.json()["access_expired"] is False

                updated = await client.put(
                    f"/api/v1/users/{created_id}",
                    headers=headers,
                    json={"password": "replacement password", "is_active": False},
                )
                assert updated.status_code == 200
                assert updated.json()["is_active"] is False
        finally:
            async with database.session() as session:
                for value in (created_id, str(creator_id)):
                    if value is None:
                        continue
                    user = await session.get(User, UUID(str(value)))
                    if user is not None:
                        await session.delete(user)
                await session.commit()
