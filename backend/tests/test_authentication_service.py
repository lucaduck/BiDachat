import asyncio
import sys
from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.core.security import hash_password
from app.database.session import Database
from app.models import AuthSession, User
from app.services.authentication_service import AuthenticationService

JWT_SECRET = "integration-jwt-secret-with-at-least-thirty-two-bytes"


@pytest.mark.integration
def test_jwt_login_rotation_reuse_revocation_and_deactivation():
    settings = Settings(jwt_secret_key=JWT_SECRET)
    if settings.database_url is None:
        pytest.skip("DATABASE_URL is not configured")

    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        runner.run(_exercise_session_lifecycle(settings))


async def _exercise_session_lifecycle(settings: Settings) -> None:
    database = Database.from_settings(settings)
    service = AuthenticationService(settings)
    user_id = uuid4()
    email = f"jwt-{user_id}@bidachat.test"
    password = "valid integration password"
    now = datetime.now(UTC)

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

        async with database.session() as session:
            assert (
                await service.login(session, email=email, password="invalid", now=now)
                is None
            )
            issued = await service.login(
                session, email=email, password=password, now=now
            )
            assert issued is not None
            await session.commit()

        async with database.session() as session:
            authenticated = await service.authenticate_access_token(
                session, issued.access_token
            )
            assert authenticated is not None
            assert authenticated.user.id == user_id
            rotated = await service.refresh(session, issued.refresh_token)
            assert rotated is not None
            assert rotated.family_id == issued.family_id
            assert rotated.refresh_token != issued.refresh_token
            await session.commit()

        async with database.session() as session:
            assert await service.refresh(session, issued.refresh_token) is None
            await session.commit()
            active = await session.scalar(
                select(AuthSession).where(
                    AuthSession.family_id == issued.family_id,
                    AuthSession.revoked_at.is_(None),
                )
            )
            assert active is None
            assert (
                await service.authenticate_access_token(session, rotated.access_token)
                is None
            )

        async with database.session() as session:
            second = await service.login(
                session, email=email, password=password, now=datetime.now(UTC)
            )
            assert second is not None
            user = await session.get(User, user_id)
            assert user is not None
            user.is_active = False
            await session.commit()

        async with database.session() as session:
            assert (
                await service.authenticate_access_token(session, second.access_token)
                is None
            )
    finally:
        async with database.session() as session:
            user = await session.get(User, user_id)
            if user is not None:
                await session.delete(user)
            await session.commit()
        await database.dispose()
