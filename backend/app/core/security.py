import base64
import binascii
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt

from app.core.config import Settings

SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_KEY_LENGTH = 64
PASSWORD_SALT_BYTES = 16
SESSION_TOKEN_BYTES = 32
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_TYPE = "access"


class InvalidAccessTokenError(ValueError):
    pass


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("Password must not be empty")

    salt = secrets.token_bytes(PASSWORD_SALT_BYTES)
    password_hash = _derive_password_hash(password, salt)
    encoded_salt = base64.urlsafe_b64encode(salt).decode("ascii")
    encoded_hash = base64.urlsafe_b64encode(password_hash).decode("ascii")
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${encoded_salt}${encoded_hash}"


def verify_password(password: str, encoded_password_hash: str) -> bool:
    try:
        algorithm, n, r, p, encoded_salt, encoded_hash = encoded_password_hash.split(
            "$"
        )
        if algorithm != "scrypt":
            return False
        if (int(n), int(r), int(p)) != (SCRYPT_N, SCRYPT_R, SCRYPT_P):
            return False
        salt = base64.urlsafe_b64decode(encoded_salt.encode("ascii"))
        expected_hash = base64.urlsafe_b64decode(encoded_hash.encode("ascii"))
    except (binascii.Error, ValueError, UnicodeEncodeError):
        return False

    actual_hash = _derive_password_hash(password, salt)
    return hmac.compare_digest(actual_hash, expected_hash)


def generate_session_token() -> str:
    return secrets.token_urlsafe(SESSION_TOKEN_BYTES)


def hash_session_token(token: str) -> str:
    if not token:
        raise ValueError("Session token must not be empty")
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    user_id: UUID,
    family_id: UUID,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> tuple[str, datetime]:
    issued_at = _aware_utc(now)
    expires_at = issued_at + timedelta(minutes=settings.jwt_access_ttl_minutes)
    payload = {
        "sub": str(user_id),
        "sid": str(family_id),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": issued_at,
        "nbf": issued_at,
        "exp": expires_at,
        "type": ACCESS_TOKEN_TYPE,
        "jti": str(uuid4()),
    }
    token = jwt.encode(
        payload,
        settings.get_jwt_secret_key(),
        algorithm=JWT_ALGORITHM,
    )
    return token, expires_at


def decode_access_token(
    token: str,
    settings: Settings,
    *,
    now: datetime | None = None,
) -> tuple[UUID, UUID]:
    if not token:
        raise InvalidAccessTokenError("Access token is required")
    try:
        payload = jwt.decode(
            token,
            settings.get_jwt_secret_key(),
            algorithms=[JWT_ALGORITHM],
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
            options={
                "require": [
                    "sub",
                    "sid",
                    "iss",
                    "aud",
                    "iat",
                    "nbf",
                    "exp",
                    "type",
                    "jti",
                ]
            },
        )
        if payload.get("type") != ACCESS_TOKEN_TYPE:
            raise InvalidAccessTokenError("Unexpected token type")
        if now is not None:
            current_time = _aware_utc(now)
            expiration = datetime.fromtimestamp(float(payload["exp"]), UTC)
            not_before = datetime.fromtimestamp(float(payload["nbf"]), UTC)
            if expiration <= current_time or not_before > current_time:
                raise InvalidAccessTokenError("Token is not active")
        return UUID(payload["sub"]), UUID(payload["sid"])
    except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, InvalidAccessTokenError):
            raise
        raise InvalidAccessTokenError("Access token is invalid") from exc


def _aware_utc(value: datetime | None) -> datetime:
    result = value if value is not None else datetime.now(UTC)
    if result.utcoffset() is None:
        raise ValueError("Datetime values must include a timezone")
    return result.astimezone(UTC)


def _derive_password_hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_KEY_LENGTH,
    )
