"""
PropDesk OS — Testes de integração da API (usando TestClient + mocks).
"""

from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.security import create_access_token, hash_password


def _make_client():
    """Create TestClient with DB dependency overridden."""
    from app.main import app
    from app.core.database import get_db

    mock_db = AsyncMock()
    mock_db.fetchrow = AsyncMock(return_value=None)
    mock_db.fetchval = AsyncMock(return_value=0)
    mock_db.fetch = AsyncMock(return_value=[])
    mock_db.execute = AsyncMock(return_value="UPDATE 1")

    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), mock_db


def _auth_headers(user_id=1, role="admin"):
    token = create_access_token({"sub": str(user_id), "role": role})
    return {"Authorization": f"Bearer {token}"}


class TestHealthEndpoint:
    def test_health(self):
        client, _ = _make_client()
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


class TestAuthEndpoints:
    def test_register_success(self):
        client, mock_db = _make_client()
        mock_db.fetchrow.side_effect = [
            None,  # no existing user
            {
                "id": 1,
                "username": "admin",
                "email": "admin@propdesk.com",
                "full_name": "Admin",
                "role": "viewer",
                "is_active": True,
                "created_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
            },
        ]

        resp = client.post(
            "/api/v1/auth/register",
            json={
                "username": "admin",
                "email": "admin@propdesk.com",
                "password": "segura123",
                "full_name": "Admin",
            },
        )
        assert resp.status_code == 201
        assert resp.json()["username"] == "admin"

    def test_register_duplicate(self):
        client, mock_db = _make_client()
        mock_db.fetchrow.return_value = {"id": 1}

        resp = client.post(
            "/api/v1/auth/register",
            json={
                "username": "admin",
                "email": "admin@propdesk.com",
                "password": "segura123",
                "full_name": "Admin",
            },
        )
        assert resp.status_code == 409

    def test_login_success(self):
        client, mock_db = _make_client()
        mock_db.fetchrow.return_value = {
            "id": 1,
            "username": "admin",
            "password_hash": hash_password("segura123"),
            "role": "admin",
            "is_active": True,
        }

        resp = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "segura123"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data
        assert data["username"] == "admin"

    def test_login_wrong_password(self):
        client, mock_db = _make_client()
        mock_db.fetchrow.return_value = {
            "id": 1,
            "username": "admin",
            "password_hash": hash_password("correta"),
            "role": "admin",
            "is_active": True,
        }

        resp = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "errada"},
        )
        assert resp.status_code == 401

    def test_login_inactive_user(self):
        client, mock_db = _make_client()
        mock_db.fetchrow.return_value = {
            "id": 1,
            "username": "admin",
            "password_hash": hash_password("segura123"),
            "role": "admin",
            "is_active": False,
        }

        resp = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "segura123"},
        )
        assert resp.status_code == 403


class TestTraderEndpoints:
    def _setup(self):
        client, mock_db = _make_client()
        headers = _auth_headers()
        # For auth dependency: get_current_user
        mock_db.fetchrow.return_value = {
            "id": 1,
            "username": "admin",
            "email": "admin@propdesk.com",
            "full_name": "Admin",
            "role": "admin",
            "is_active": True,
        }
        return client, mock_db, headers

    def test_list_traders(self):
        client, mock_db, headers = self._setup()
        mock_db.fetchval.return_value = 0
        mock_db.fetch.return_value = []

        resp = client.get("/api/v1/traders", headers=headers)
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    def test_get_trader_not_found(self):
        client, mock_db, headers = self._setup()
        mock_db.fetchrow.side_effect = [
            # First call: auth check
            {
                "id": 1,
                "username": "admin",
                "email": "admin@propdesk.com",
                "full_name": "Admin",
                "role": "admin",
                "is_active": True,
            },
            # Second call: trader lookup
            None,
        ]

        resp = client.get("/api/v1/traders/999", headers=headers)
        assert resp.status_code == 404

    def test_create_trader_success(self):
        client, mock_db, headers = self._setup()
        mock_db.fetchrow.side_effect = [
            # auth check
            {
                "id": 1,
                "username": "admin",
                "email": "admin@propdesk.com",
                "full_name": "Admin",
                "role": "admin",
                "is_active": True,
            },
            # email check
            None,
            # INSERT returning
            {
                "id": 1,
                "uuid": "abc-123",
                "name": "João",
                "email": "joao@example.com",
                "phone": None,
                "document_cpf": None,
                "country": "Brasil",
                "phase": "FASE1",
                "account_size": 100000.0,
                "account_currency": "USD",
                "account_number": None,
                "kyc_status": "not_submitted",
                "kyc_submitted_at": None,
                "kyc_approved_at": None,
                "kyc_reviewer": None,
                "dd_daily_current_pct": 0.0,
                "dd_max_current_pct": 0.0,
                "equity_peak_today": None,
                "created_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
                "updated_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
                "notes": None,
            },
        ]

        resp = client.post(
            "/api/v1/traders",
            headers=headers,
            json={
                "name": "João",
                "email": "joao@example.com",
                "account_size": 100000.0,
            },
        )
        assert resp.status_code == 201
        assert resp.json()["name"] == "João"

    def test_unauthorized_access(self):
        client, _, _ = self._setup()
        resp = client.get("/api/v1/traders")
        assert resp.status_code == 403


class TestDashboardEndpoints:
    def test_dashboard_summary(self):
        client, mock_db = _make_client()
        headers = _auth_headers()

        mock_db.fetchrow.return_value = {
            "id": 1,
            "username": "admin",
            "email": "admin@propdesk.com",
            "full_name": "Admin",
            "role": "admin",
            "is_active": True,
        }
        mock_db.fetchval.return_value = 5

        resp = client.get("/api/v1/dashboard/summary", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "total_traders" in data
        assert "pending_payouts" in data

    def test_dashboard_alerts(self):
        client, mock_db = _make_client()
        headers = _auth_headers()

        mock_db.fetchrow.return_value = {
            "id": 1,
            "username": "admin",
            "email": "admin@propdesk.com",
            "full_name": "Admin",
            "role": "admin",
            "is_active": True,
        }
        mock_db.fetch.return_value = []

        resp = client.get("/api/v1/dashboard/alerts", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert "payouts_today" in data
        assert "dd_violations_24h" in data


class TestPayoutEndpoints:
    def test_list_payouts(self):
        client, mock_db = _make_client()
        headers = _auth_headers()

        mock_db.fetchrow.return_value = {
            "id": 1,
            "username": "admin",
            "email": "admin@propdesk.com",
            "full_name": "Admin",
            "role": "admin",
            "is_active": True,
        }
        mock_db.fetchval.return_value = 0
        mock_db.fetch.return_value = []

        resp = client.get("/api/v1/payouts", headers=headers)
        assert resp.status_code == 200

    def test_create_payout_kyc_not_approved(self):
        client, mock_db = _make_client()
        headers = _auth_headers()

        mock_db.fetchrow.side_effect = [
            # auth
            {
                "id": 1,
                "username": "admin",
                "email": "admin@propdesk.com",
                "full_name": "Admin",
                "role": "admin",
                "is_active": True,
            },
            # trader lookup
            {
                "id": 1,
                "phase": "FASE1",
                "kyc_status": "not_submitted",
            },
        ]

        resp = client.post(
            "/api/v1/payouts",
            headers=headers,
            json={
                "trader_id": 1,
                "amount": 5000,
                "method": "PIX",
                "pix_key": "joao@pix.com",
            },
        )
        assert resp.status_code == 400
        assert "KYC" in resp.json()["detail"]
