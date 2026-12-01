from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import (
    InvalidAccessTokenError,
    create_access_token,
    decode_access_token,
    generate_session_token,
    hash_session_token,
    verify_password,
)
from app.models import AuthSession, User


@dataclass(frozen=True, slots=True)
class IssuedSession:
    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime
    family_id: UUID
    role: str


@dataclass(frozen=True, slots=True)
class AuthenticatedSession:
    user: User
    family_id: UUID


class AuthenticationService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def login(
        self,
        session: AsyncSession,
        *,
        email: str,
        password: str,
        now: datetime | None = None,
    ) -> IssuedSession | None:
        current_time = _get_aware_time(now)
        normalized_email = email.strip().lower()
        user = await session.scalar(select(User).where(User.email == normalized_email))

        if (
            user is None
            or not user.is_active
            or user.access_expired(current_time.date())
        ):
            _consume_password_verification(password)
            return None
        if not verify_password(password, user.password_hash):
            return None

        return await self._create_session(
            session,
            user=user,
            family_id=uuid4(),
            now=current_time,
        )

    async def authenticate_access_token(
        self,
        session: AsyncSession,
        token: str,
        *,
        now: datetime | None = None,
    ) -> AuthenticatedSession | None:
        current_time = _get_aware_time(now)
        try:
            user_id, family_id = decode_access_token(
                token,
                self.settings,
                now=current_time,
            )
        except InvalidAccessTokenError:
            return None

        user = await session.scalar(
            select(User)
            .join(AuthSession, AuthSession.user_id == User.id)
            .where(
                User.id == user_id,
                User.is_active.is_(True),
                or_(
                    User.access_ends_on.is_(None),
                    User.access_ends_on >= current_time.date(),
                ),
                AuthSession.family_id == family_id,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > current_time,
            )
            .limit(1)
        )
        if user is None:
            return None
        return AuthenticatedSession(user=user, family_id=family_id)

    async def refresh(
        self,
        session: AsyncSession,
        refresh_token: str,
        *,
        now: datetime | None = None,
    ) -> IssuedSession | None:
        current_time = _get_aware_time(now)
        stored = await session.scalar(
            select(AuthSession)
            .where(AuthSession.refresh_token_hash == hash_session_token(refresh_token))
            .with_for_update()
        )
        if stored is None:
            return None
        if stored.replaced_by_id is not None:
            await self.revoke_family(session, stored.family_id, now=current_time)
            return None
        if stored.revoked_at is not None or stored.expires_at <= current_time:
            return None

        user = await session.get(User, stored.user_id, with_for_update=True)
        if (
            user is None
            or not user.is_active
            or user.access_expired(current_time.date())
        ):
            await self.revoke_family(session, stored.family_id, now=current_time)
            return None

        stored.revoked_at = current_time
        issued = await self._create_session(
            session,
            user=user,
            family_id=stored.family_id,
            now=current_time,
        )
        replacement = await session.scalar(
            select(AuthSession).where(
                AuthSession.refresh_token_hash
                == hash_session_token(issued.refresh_token)
            )
        )
        if replacement is None:
            raise RuntimeError("Refresh rotation did not create a replacement")
        stored.replaced_by_id = replacement.id
        await session.flush()
        return issued

    async def revoke_family(
        self,
        session: AsyncSession,
        family_id: UUID,
        *,
        now: datetime | None = None,
    ) -> None:
        current_time = _get_aware_time(now)
        await session.execute(
            update(AuthSession)
            .where(
                AuthSession.family_id == family_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=current_time)
        )
        await session.flush()

    async def revoke_all_for_user(
        self,
        session: AsyncSession,
        user_id: UUID,
        *,
        now: datetime | None = None,
    ) -> None:
        current_time = _get_aware_time(now)
        await session.execute(
            update(AuthSession)
            .where(
                AuthSession.user_id == user_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=current_time)
        )
        await session.flush()

    async def _create_session(
        self,
        session: AsyncSession,
        *,
        user: User,
        family_id: UUID,
        now: datetime,
    ) -> IssuedSession:
        refresh_token = generate_session_token()
        refresh_expires_at = now + timedelta(
            minutes=self.settings.jwt_refresh_ttl_minutes
        )
        session.add(
            AuthSession(
                user_id=user.id,
                refresh_token_hash=hash_session_token(refresh_token),
                family_id=family_id,
                created_at=now,
                expires_at=refresh_expires_at,
            )
        )
        await session.flush()
        access_token, access_expires_at = create_access_token(
            user.id,
            family_id,
            self.settings,
            now=now,
        )
        return IssuedSession(
            access_token=access_token,
            access_expires_at=access_expires_at,
            refresh_token=refresh_token,
            refresh_expires_at=refresh_expires_at,
            family_id=family_id,
            role=user.role,
        )


def _get_aware_time(value: datetime | None) -> datetime:
    result = value if value is not None else datetime.now(UTC)
    if result.utcoffset() is None:
        raise ValueError("Datetime values must include a timezone")
    return result.astimezone(UTC)


def _consume_password_verification(password: str) -> None:
    verify_password(
        password,
        "scrypt$16384$8$1$AAAAAAAAAAAAAAAAAAAAAA==$"
        "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
        "AAAAAAAAAAAAAAAAAAAAAA==",
    )
