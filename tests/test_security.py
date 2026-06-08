"""
PropDesk OS — Testes de autenticação e segurança.
"""

from datetime import timedelta

import pytest

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


class TestPasswordHashing:
    def test_hash_and_verify(self):
        password = "minhasenha123"
        hashed = hash_password(password)
        assert hashed != password
        assert verify_password(password, hashed) is True

    def test_wrong_password(self):
        hashed = hash_password("correta")
        assert verify_password("errada", hashed) is False

    def test_different_hashes(self):
        h1 = hash_password("mesma")
        h2 = hash_password("mesma")
        assert h1 != h2  # bcrypt uses random salt


class TestJWT:
    def test_create_and_decode(self):
        data = {"sub": "42", "role": "admin"}
        token = create_access_token(data)
        decoded = decode_access_token(token)
        assert decoded is not None
        assert decoded["sub"] == "42"
        assert decoded["role"] == "admin"
        assert "exp" in decoded

    def test_expired_token(self):
        token = create_access_token(
            {"sub": "1"}, expires_delta=timedelta(seconds=-1)
        )
        decoded = decode_access_token(token)
        assert decoded is None

    def test_invalid_token(self):
        decoded = decode_access_token("invalid.token.here")
        assert decoded is None

    def test_tampered_token(self):
        token = create_access_token({"sub": "1"})
        tampered = token[:-5] + "XXXXX"
        decoded = decode_access_token(tampered)
        assert decoded is None

    def test_custom_expiry(self):
        token = create_access_token(
            {"sub": "1"}, expires_delta=timedelta(hours=24)
        )
        decoded = decode_access_token(token)
        assert decoded is not None
