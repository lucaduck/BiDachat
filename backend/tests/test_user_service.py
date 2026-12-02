import asyncio
import sys
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import update

from app.core.config import Settings
from app.core.security import hash_password
from app.database.session import Database
from app.models import User
from app.models.user import ADMINISTRATOR, TECHNICIAN
from app.services.authentication_service import AuthenticationService
from app.services.user_service import (
    DuplicateUserEmailError,
    InvalidAccessPeriodError,
    LastActiveAdministratorError,
    UserService,
)

JWT_SECRET = "users-jwt-secret-with-at-least-thirty-two-characters"


@pytest.mark.integration
def test_profiles_and_last_active_administrator_protection():
    settings = Settings(jwt_secret_key=JWT_SECRET)
    if settings.database_url is None:
        pytest.skip("DATABASE_URL is not configured")
    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    with asyncio.Runner(loop_factory=loop_factory) as runner:
        runner.run(_exercise_users(settings))


async def _exercise_users(settings: Settings) -> None:
    database = Database.from_settings(settings)
    authentication = AuthenticationService(settings)
    service = UserService(authentication)
    creator_id = uuid4()
    created_id = None
    now = datetime.now(UTC)
    try:
        async with database.session() as session:
            session.add(
                User(
                    full_name="QA account",
                    id=creator_id,
                    email=f"creator-{creator_id}@bidachat.test",
                    password_hash=hash_password("creator password"),
                    role=ADMINISTRATOR,
                )
            )
            await session.commit()

        async with database.session() as session:
            created = await service.create_user(
                session,
                full_name="Created account",
                email=f"ADMIN-{creator_id}@BIDACHAT.TEST",
                password="new password",
                created_by=creator_id,
                role=TECHNICIAN,
            )
            created_id = created.id
            assert created.email == f"admin-{creator_id}@bidachat.test"
            assert created.created_by == creator_id
            assert created.role == TECHNICIAN
            with pytest.raises(DuplicateUserEmailError):
                await service.create_user(
                    session,
                    full_name="Duplicate",
                    email=created.email,
                    password="other password",
                    created_by=creator_id,
                    role=TECHNICIAN,
                )
            await session.commit()

        async with database.session() as session:
            stored = await session.get(User, created_id)
            assert stored is not None
            created_at = stored.created_at
            await service.update_user(
                session,
                user_id=created_id,
                is_active=False,
                now=now,
            )
            await session.commit()

        async with database.session() as session:
            # Editing an account keeps its creation time (database-design.md).
            edited = await session.get(User, created_id)
            assert edited is not None
            assert edited.created_at == created_at
            assert edited.updated_at == now

        async with database.session() as session:
            await session.execute(
                update(User).where(User.id != creator_id).values(is_active=False)
            )
            with pytest.raises(LastActiveAdministratorError):
                await service.update_user(
                    session,
                    user_id=creator_id,
                    is_active=False,
                    now=now,
                )
            await session.rollback()

        async with database.session() as session:
            await session.execute(
                update(User).where(User.id != creator_id).values(is_active=False)
            )
            with pytest.raises(LastActiveAdministratorError):
                await service.update_user(
                    session, user_id=creator_id, role=TECHNICIAN, now=now
                )
            await session.rollback()

        yesterday = now.date() - timedelta(days=1)
        async with database.session() as session:
            await session.execute(
                update(User).where(User.id != creator_id).values(is_active=False)
            )
            # Expiring the last usable administrator would lock everyone out.
            with pytest.raises(LastActiveAdministratorError):
                await service.update_user(
                    session,
                    user_id=creator_id,
                    registered_on=date(2026, 1, 1),
                    access_ends_on=yesterday,
                    now=now,
                )
            await session.rollback()

        async with database.session() as session:
            with pytest.raises(InvalidAccessPeriodError):
                await service.create_user(
                    session,
                    full_name="Backwards",
                    email=f"backwards-{creator_id}@bidachat.test",
                    password="password",
                    created_by=creator_id,
                    role=TECHNICIAN,
                    registered_on=date(2026, 6, 1),
                    access_ends_on=date(2026, 5, 31),
                )
            await session.rollback()

        async with database.session() as session:
            # With a second active administrator the first may become technician.
            await service.update_user(
                session, user_id=created_id, is_active=True, role=ADMINISTRATOR, now=now
            )
            demoted = await service.update_user(
                session, user_id=creator_id, role=TECHNICIAN, now=now
            )
            assert demoted.role == TECHNICIAN
            await session.rollback()
            creator = await session.get(User, creator_id)
            assert creator is not None and creator.is_active
            assert creator.role == ADMINISTRATOR
    finally:
        async with database.session() as session:
            for user_id in (created_id, creator_id):
                if user_id is None:
                    continue
                user = await session.get(User, user_id)
                if user is not None:
                    await session.delete(user)
            await session.commit()
        await database.dispose()
