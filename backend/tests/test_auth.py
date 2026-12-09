"""Authentication: JWT issuance and verification."""

import pytest

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password


def test_hash_and_verify_password():
    hashed = hash_password("secret123")
    assert verify_password("secret123", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_create_and_decode_token():
    token = create_access_token(data={"sub": "user-123"})
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "user-123"


def test_decode_invalid_token_returns_none():
    assert decode_access_token("not.a.valid.token") is None


def test_startup_security_passes_with_strong_secret():
    from app.main import _validate_startup_security, INSECURE_SECRET_VALUES

    secret = "x" * 64
    assert secret not in INSECURE_SECRET_VALUES
    _validate_startup_security()  # must not raise


class _FakeSettings:
    def __init__(self, secret_key):
        self.secret_key = secret_key


@pytest.mark.parametrize(
    "bad_secret",
    [
        None,
        "",
        "change-me",
        "change-me-to-a-strong-random-secret-in-production",
        "development-secret",
        "insecure",
        "secret",
        "your-secret-key",
        "short",  # under 16 chars
    ],
)
def test_startup_security_fails_with_weak_or_missing_secret(monkeypatch, bad_secret):
    from app import main

    monkeypatch.setattr(main, "settings", _FakeSettings(bad_secret))
    with pytest.raises(RuntimeError, match="security check failed"):
        main._validate_startup_security()
