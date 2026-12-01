from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import (
    InvalidAccessTokenError,
    create_access_token,
    decode_access_token,
)

SECRET = "test-jwt-secret-that-is-longer-than-thirty-two-bytes"


def _settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "jwt_secret_key": SECRET,
        "jwt_issuer": "issuer-test",
        "jwt_audience": "audience-test",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_access_token_contains_required_claims_and_round_trips() -> None:
    settings = _settings()
    user_id = uuid4()
    family_id = uuid4()
    now = datetime.now(UTC).replace(microsecond=0)

    token, expires_at = create_access_token(user_id, family_id, settings, now=now)
    claims = jwt.decode(
        token,
        SECRET,
        algorithms=["HS256"],
        audience=settings.jwt_audience,
        issuer=settings.jwt_issuer,
    )

    assert claims["sub"] == str(user_id)
    assert claims["sid"] == str(family_id)
    assert claims["type"] == "access"
    assert "email" not in claims
    assert "password" not in claims
    assert expires_at == now + timedelta(minutes=settings.jwt_access_ttl_minutes)
    assert decode_access_token(token, settings) == (user_id, family_id)


@pytest.mark.parametrize(
    ("claim", "value"),
    [("aud", "wrong-audience"), ("iss", "wrong-issuer"), ("type", "refresh")],
)
def test_access_token_rejects_wrong_security_claims(claim: str, value: str) -> None:
    settings = _settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(uuid4()),
        "sid": str(uuid4()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(minutes=5),
        "type": "access",
        "jti": str(uuid4()),
    }
    payload[claim] = value
    token = jwt.encode(payload, SECRET, algorithm="HS256")

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(token, settings)


def test_access_token_rejects_expiration_and_wrong_signature() -> None:
    settings = _settings()
    now = datetime.now(UTC)
    expired = jwt.encode(
        {
            "sub": str(uuid4()),
            "sid": str(uuid4()),
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "iat": now - timedelta(minutes=10),
            "nbf": now - timedelta(minutes=10),
            "exp": now - timedelta(minutes=1),
            "type": "access",
            "jti": str(uuid4()),
        },
        SECRET,
        algorithm="HS256",
    )
    valid, _ = create_access_token(uuid4(), uuid4(), settings, now=now)

    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(expired, settings)
    with pytest.raises(InvalidAccessTokenError):
        decode_access_token(
            valid, _settings(jwt_secret_key="another-secret-that-is-long-enough-123")
        )


def test_jwt_secret_requires_at_least_thirty_two_bytes() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, jwt_secret_key="too-short")
