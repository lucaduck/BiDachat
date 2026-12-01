from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import User
from app.services.authentication_service import AuthenticationService


class UserNotFoundError(LookupError):
    pass


class DuplicateUserEmailError(ValueError):
    pass


class LastActiveUserError(ValueError):
    pass


class UserService:
    def __init__(self, authentication_service: AuthenticationService) -> None:
        self.authentication_service = authentication_service

    async def list_users(self, session: AsyncSession) -> list[User]:
        result = await session.scalars(
            select(User).order_by(User.created_at, User.email)
        )
        return list(result)

    async def get_user(self, session: AsyncSession, user_id: UUID) -> User:
        user = await session.get(User, user_id)
        if user is None:
            raise UserNotFoundError
        return user

    async def create_user(
        self,
        session: AsyncSession,
        *,
        email: str,
        password: str,
        created_by: UUID,
    ) -> User:
        normalized_email = email.strip().lower()
        if await session.scalar(select(User.id).where(User.email == normalized_email)):
            raise DuplicateUserEmailError
        user = User(
            id=uuid4(),
            email=normalized_email,
            password_hash=hash_password(password),
            created_by=created_by,
        )
        session.add(user)
        await session.flush()
        return user

    async def update_user(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        email: str | None = None,
        password: str | None = None,
        is_active: bool | None = None,
        now: datetime | None = None,
    ) -> User:
        current_time = now or datetime.now(UTC)
        user = await session.scalar(
            select(User).where(User.id == user_id).with_for_update()
        )
        if user is None:
            raise UserNotFoundError

        if email is not None:
            normalized_email = email.strip().lower()
            duplicate = await session.scalar(
                select(User.id).where(
                    User.email == normalized_email,
                    User.id != user_id,
                )
            )
            if duplicate is not None:
                raise DuplicateUserEmailError
            user.email = normalized_email

        revoke_sessions = password is not None
        if password is not None:
            user.password_hash = hash_password(password)

        if is_active is not None and is_active != user.is_active:
            if not is_active:
                active_ids = list(
                    await session.scalars(
                        select(User.id)
                        .where(User.is_active.is_(True))
                        .with_for_update()
                    )
                )
                if len(active_ids) <= 1:
                    raise LastActiveUserError
                revoke_sessions = True
            user.is_active = is_active

        user.updated_at = current_time
        if revoke_sessions:
            await self.authentication_service.revoke_all_for_user(
                session,
                user.id,
                now=current_time,
            )
        await session.flush()
        return user
