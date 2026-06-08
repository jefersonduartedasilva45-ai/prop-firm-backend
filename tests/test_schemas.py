"""
PropDesk OS — Testes de validação de schemas Pydantic.
"""

import pytest
from pydantic import ValidationError

from app.models.schemas import (
    ContractCreate,
    PayoutCreate,
    PayoutMethod,
    TaskCreate,
    TaskPriority,
    TraderCreate,
    TraderPhase,
    TraderPhaseUpdate,
    UserCreate,
    UserRole,
    ViolationCreate,
    ViolationType,
)


class TestUserCreate:
    def test_valid_user(self):
        user = UserCreate(
            username="admin",
            email="admin@propdesk.com",
            password="segura123",
            full_name="Admin User",
        )
        assert user.role == UserRole.VIEWER

    def test_short_username(self):
        with pytest.raises(ValidationError):
            UserCreate(
                username="ab",
                email="x@x.com",
                password="segura123",
                full_name="Test",
            )

    def test_short_password(self):
        with pytest.raises(ValidationError):
            UserCreate(
                username="admin",
                email="x@x.com",
                password="12345",
                full_name="Test",
            )

    def test_invalid_email(self):
        with pytest.raises(ValidationError):
            UserCreate(
                username="admin",
                email="not-an-email",
                password="segura123",
                full_name="Test",
            )


class TestTraderCreate:
    def test_valid_trader(self):
        trader = TraderCreate(
            name="João Silva",
            email="joao@example.com",
            account_size=100000.0,
        )
        assert trader.country == "Brasil"
        assert trader.account_currency == "USD"

    def test_invalid_account_size(self):
        with pytest.raises(ValidationError):
            TraderCreate(
                name="João",
                email="joao@example.com",
                account_size=-100,
            )

    def test_zero_account_size(self):
        with pytest.raises(ValidationError):
            TraderCreate(
                name="João",
                email="joao@example.com",
                account_size=0,
            )

    def test_short_name(self):
        with pytest.raises(ValidationError):
            TraderCreate(
                name="J",
                email="joao@example.com",
                account_size=50000,
            )


class TestTraderPhaseUpdate:
    def test_valid_phases(self):
        for phase in TraderPhase:
            update = TraderPhaseUpdate(phase=phase)
            assert update.phase == phase

    def test_invalid_phase(self):
        with pytest.raises(ValidationError):
            TraderPhaseUpdate(phase="FASE3")


class TestContractCreate:
    def test_valid_contract(self):
        contract = ContractCreate(
            trader_id=1,
            phase="FASE1",
            account_size=100000.0,
            profit_target_pct=8.0,
            duration_days=30,
        )
        assert contract.dd_daily_limit_pct == 5.0

    def test_invalid_phase(self):
        with pytest.raises(ValidationError):
            ContractCreate(
                trader_id=1,
                phase="FASE3",
                account_size=100000.0,
                profit_target_pct=8.0,
                duration_days=30,
            )

    def test_negative_duration(self):
        with pytest.raises(ValidationError):
            ContractCreate(
                trader_id=1,
                phase="FASE1",
                account_size=100000.0,
                profit_target_pct=8.0,
                duration_days=-1,
            )


class TestPayoutCreate:
    def test_valid_payout(self):
        payout = PayoutCreate(
            trader_id=1,
            amount=5000.0,
            method=PayoutMethod.PIX,
            pix_key="joao@example.com",
        )
        assert payout.currency == "USD"

    def test_zero_amount(self):
        with pytest.raises(ValidationError):
            PayoutCreate(
                trader_id=1,
                amount=0,
                method=PayoutMethod.PIX,
            )

    def test_all_methods(self):
        for method in PayoutMethod:
            payout = PayoutCreate(trader_id=1, amount=1000, method=method)
            assert payout.method == method


class TestViolationCreate:
    def test_valid_violation(self):
        v = ViolationCreate(
            trader_id=1,
            violation_type=ViolationType.DAILY,
            equity_at_violation=95000,
            equity_peak=100000,
            amount_breached=5000,
            pct_breached=5.0,
        )
        assert v.auto_closed is True

    def test_both_types(self):
        for vt in ViolationType:
            v = ViolationCreate(trader_id=1, violation_type=vt)
            assert v.violation_type == vt


class TestTaskCreate:
    def test_valid_task(self):
        from datetime import date

        task = TaskCreate(
            title="Revisar KYC do trader",
            due_date=date.today(),
        )
        assert task.priority == TaskPriority.MEDIUM

    def test_short_title(self):
        from datetime import date

        with pytest.raises(ValidationError):
            TaskCreate(title="AB", due_date=date.today())

    def test_all_priorities(self):
        from datetime import date

        for p in TaskPriority:
            task = TaskCreate(title="Test task", due_date=date.today(), priority=p)
            assert task.priority == p
