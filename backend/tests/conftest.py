import pytest


@pytest.fixture(autouse=True)
def configure_test_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "automated-test-jwt-secret-with-at-least-thirty-two-bytes",
    )
