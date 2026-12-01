import asyncio
import sys
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.security import hash_password
from app.main import create_app
from app.models import User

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
                        id=creator_id,
                        email=creator_email,
                        password_hash=hash_password("creator password"),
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
                token = login.json()["access_token"]
                headers = {"Authorization": f"Bearer {token}"}

                created = await client.post(
                    "/api/v1/users",
                    headers=headers,
                    json={
                        "email": f"SECOND-{creator_id}@BIDACHAT.TEST",
                        "password": "second password",
                    },
                )
                assert created.status_code == 201
                payload = created.json()
                created_id = payload["id"]
                assert payload["created_by"] == str(creator_id)
                assert payload["email"] == f"second-{creator_id}@bidachat.test"
                assert "password" not in payload
                assert "password_hash" not in payload

                duplicate = await client.post(
                    "/api/v1/users",
                    headers=headers,
                    json={"email": payload["email"], "password": "other"},
                )
                assert duplicate.status_code == 409
                listed = await client.get("/api/v1/users", headers=headers)
                assert listed.status_code == 200
                assert any(item["id"] == created_id for item in listed.json())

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
