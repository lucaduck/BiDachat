from datetime import UTC, date, datetime
from uuid import UUID, uuid4

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models import User
from app.models.user import ADMINISTRATOR
from app.services.authentication_service import AuthenticationService

UNSET = object()


class UserNotFoundError(LookupError):
    pass


class DuplicateUserEmailError(ValueError):
    pass


class LastActiveAdministratorError(ValueError):
    """The change would leave no active, unexpired administrator (RF-42)."""


class InvalidAccessPeriodError(ValueError):
    """The access end date is earlier than the registration date (RF-48)."""


def _check_period(registered_on: date, access_ends_on: date | None) -> None:
    if access_ends_on is not None and access_ends_on < registered_on:
        raise InvalidAccessPeriodError


def _usable_administrator(
    role: str, is_active: bool, access_ends_on: date | None, today: date
) -> bool:
    return (
        role == ADMINISTRATOR
        and is_active
        and (access_ends_on is None or access_ends_on >= today)
    )


class UserService:
    def __init__(self, authentication_service: AuthenticationService) -> None:
        self.authentication_service = authentication_service

    async def list_users(self, session: AsyncSession) -> list[User]:
        result = await session.scalars(
            select(User).order_by(User.full_name, User.email)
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
        full_name: str,
        email: str,
        password: str,
        created_by: UUID,
        role: str,
        registered_on: date | None = None,
        access_ends_on: date | None = None,
        today: date | None = None,
    ) -> User:
        registration = registered_on or today or datetime.now(UTC).date()
        _check_period(registration, access_ends_on)
        normalized_email = email.strip().lower()
        if await session.scalar(select(User.id).where(User.email == normalized_email)):
            raise DuplicateUserEmailError
        user = User(
            id=uuid4(),
            full_name=full_name,
            email=normalized_email,
            password_hash=hash_password(password),
            created_by=created_by,
            role=role,
            registered_on=registration,
            access_ends_on=access_ends_on,
        )
        session.add(user)
        await session.flush()
        return user

    async def update_user(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        full_name: str | None = None,
        email: str | None = None,
        password: str | None = None,
        is_active: bool | None = None,
        role: str | None = None,
        registered_on: date | None = None,
        access_ends_on: date | None | object = UNSET,
        now: datetime | None = None,
    ) -> User:
        current_time = now or datetime.now(UTC)
        today = current_time.astimezone(UTC).date()
        user = await session.scalar(
            select(User).where(User.id == user_id).with_for_update()
        )
        if user is None:
            raise UserNotFoundError

        new_role = role or user.role
        new_active = user.is_active if is_active is None else is_active
        new_registration = registered_on or user.registered_on
        new_end = user.access_ends_on if access_ends_on is UNSET else access_ends_on
        _check_period(new_registration, new_end)

        was_usable = _usable_administrator(
            user.role, user.is_active, user.access_ends_on, today
        )
        stays_usable = _usable_administrator(new_role, new_active, new_end, today)
        if was_usable and not stays_usable:
            others = await session.scalar(
                select(User.id)
                .where(
                    User.id != user.id,
                    User.role == ADMINISTRATOR,
                    User.is_active.is_(True),
                    or_(User.access_ends_on.is_(None), User.access_ends_on >= today),
                )
                .limit(1)
                .with_for_update()
            )
            if others is None:
                raise LastActiveAdministratorError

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
        if full_name is not None:
            user.full_name = full_name
        if new_active != user.is_active:
            revoke_sessions = revoke_sessions or not new_active
            user.is_active = new_active
        if new_role != user.role:
            user.role = new_role
            revoke_sessions = True
        user.registered_on = new_registration
        user.access_ends_on = new_end

        user.updated_at = current_time
        if revoke_sessions:
            await self.authentication_service.revoke_all_for_user(
                session,
                user.id,
                now=current_time,
            )
        await session.flush()
        return user
