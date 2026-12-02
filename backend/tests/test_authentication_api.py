import asyncio
import sys
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.core.security import hash_password
from app.main import create_app
from app.models import User

JWT_SECRET = "api-jwt-secret-with-at-least-thirty-two-characters"
ORIGIN = "http://testserver"


@pytest.mark.integration
def test_login_refresh_and_logout_api_flow():
    settings = Settings(jwt_secret_key=JWT_SECRET)
    if settings.database_url is None:
        pytest.skip("DATABASE_URL is not configured")

    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        runner.run(_exercise_api(settings))


async def _exercise_api(settings: Settings) -> None:
    application = create_app(settings)
    user_id = uuid4()
    email = f"api-auth-{user_id}@bidachat.test"
    password = "valid API integration password"

    async with application.router.lifespan_context(application):
        database = application.state.database
        try:
            async with database.session() as session:
                session.add(
                    User(
                        full_name="QA account",
                        id=user_id,
                        email=email,
                        password_hash=hash_password(password),
                    )
                )
                await session.commit()

            transport = ASGITransport(app=application)
            async with AsyncClient(
                transport=transport,
                base_url=ORIGIN,
            ) as client:
                login_response = await client.post(
                    "/api/v1/auth/login",
                    json={"email": email, "password": password},
                )
                assert login_response.status_code == 200
                assert login_response.json()["token_type"] == "bearer"
                cookie = login_response.headers["set-cookie"].lower()
                assert "httponly" in cookie
                assert "samesite=strict" in cookie
                assert "path=/api/v1/auth" in cookie
                access_token = login_response.json()["access_token"]

                missing_origin = await client.post("/api/v1/auth/refresh")
                assert missing_origin.status_code == 403
                refreshed = await client.post(
                    "/api/v1/auth/refresh",
                    headers={"Origin": ORIGIN},
                )
                assert refreshed.status_code == 200
                rotated_access_token = refreshed.json()["access_token"]
                assert rotated_access_token != access_token

                logout_response = await client.post(
                    "/api/v1/auth/logout",
                    headers={
                        "Authorization": f"Bearer {rotated_access_token}",
                        "Origin": ORIGIN,
                    },
                )
                assert logout_response.status_code == 204
                assert "max-age=0" in logout_response.headers["set-cookie"].lower()

                revoked = await client.get(
                    "/api/v1/users",
                    headers={"Authorization": f"Bearer {rotated_access_token}"},
                )
                assert revoked.status_code == 401
        finally:
            async with database.session() as session:
                user = await session.get(User, user_id)
                if user is not None:
                    await session.delete(user)
                    await session.commit()
