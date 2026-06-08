"""
PropDesk OS — Fixtures de teste.
"""

import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.core.security import create_access_token, hash_password


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_db():
    """Mock de conexão asyncpg."""
    conn = AsyncMock()
    conn.fetchrow = AsyncMock(return_value=None)
    conn.fetchval = AsyncMock(return_value=0)
    conn.fetch = AsyncMock(return_value=[])
    conn.execute = AsyncMock(return_value="UPDATE 1")
    return conn


@pytest.fixture
def sample_trader():
    return {
        "id": 1,
        "uuid": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
        "name": "João Silva",
        "email": "joao@example.com",
        "phone": "+5511999999999",
        "document_cpf": "123.456.789-00",
        "country": "Brasil",
        "phase": "FASE1",
        "account_size": 100000.00,
        "account_currency": "USD",
        "account_number": "MT4-12345",
        "kyc_status": "approved",
        "kyc_submitted_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
        "kyc_approved_at": datetime(2025, 1, 2, tzinfo=timezone.utc),
        "kyc_reviewer": "admin",
        "dd_daily_current_pct": 0.0,
        "dd_max_current_pct": 0.0,
        "equity_peak_today": 100000.00,
        "created_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
        "updated_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
        "notes": None,
    }


@pytest.fixture
def sample_user():
    return {
        "id": 1,
        "username": "admin",
        "email": "admin@propdesk.com",
        "full_name": "Admin User",
        "role": "admin",
        "is_active": True,
        "password_hash": hash_password("admin123"),
        "created_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
        "updated_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
    }


@pytest.fixture
def auth_token(sample_user):
    return create_access_token(
        {"sub": str(sample_user["id"]), "role": sample_user["role"]}
    )


@pytest.fixture
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}"}
