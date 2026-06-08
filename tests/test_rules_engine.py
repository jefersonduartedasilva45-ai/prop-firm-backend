"""
PropDesk OS — Testes do motor de regras de trading.
"""

from datetime import datetime, timedelta, timezone

import pytest

from app.services.rules_engine import (
    AccountSnapshot,
    check_contract_expiry,
    check_daily_drawdown,
    check_max_drawdown,
    check_profit_target,
    check_weekend_position,
    evaluate_phase_transition,
    run_full_account_check,
)


class TestDailyDrawdown:
    def test_no_violation_zero_loss(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=103_000,
            equity_peak_today=103_000,
            balance=100_000,
        )
        result = check_daily_drawdown(snapshot)
        assert result.passed is True
        assert result.rule_name == "daily_drawdown"

    def test_no_violation_small_loss(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=100_000,
            equity_peak_today=103_000,
            balance=100_000,
        )
        result = check_daily_drawdown(snapshot)
        assert result.passed is True
        assert result.value is not None
        assert result.value < 5.0

    def test_violation_at_limit(self):
        # Pico 103K, 5% = $5150, equity = 103K - 5150 = 97850
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=97_850,
            equity_peak_today=103_000,
            balance=100_000,
        )
        result = check_daily_drawdown(snapshot)
        assert result.passed is False

    def test_violation_exceeds_limit(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=95_000,
            equity_peak_today=103_000,
            balance=100_000,
        )
        result = check_daily_drawdown(snapshot)
        assert result.passed is False

    def test_custom_dd_limit(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=97_000,
            equity_peak_today=100_000,
            balance=100_000,
            dd_daily_limit_pct=4.0,
        )
        result = check_daily_drawdown(snapshot)
        assert result.passed is True  # 3% < 4%

    def test_zero_equity_peak(self):
        snapshot = AccountSnapshot(
            account_size=0,
            equity=0,
            equity_peak_today=0,
            balance=0,
        )
        result = check_daily_drawdown(snapshot)
        assert result.passed is True


class TestMaxDrawdown:
    def test_no_violation(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=95_000,
            equity_peak_today=100_000,
            balance=100_000,
        )
        result = check_max_drawdown(snapshot)
        assert result.passed is True

    def test_violation_at_limit(self):
        # 10% of 100K = $10K, equity = 90K
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=90_000,
            equity_peak_today=100_000,
            balance=100_000,
        )
        result = check_max_drawdown(snapshot)
        assert result.passed is False

    def test_violation_beyond_limit(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=85_000,
            equity_peak_today=100_000,
            balance=100_000,
        )
        result = check_max_drawdown(snapshot)
        assert result.passed is False

    def test_profit_no_violation(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=110_000,
            equity_peak_today=110_000,
            balance=110_000,
        )
        result = check_max_drawdown(snapshot)
        assert result.passed is True


class TestProfitTarget:
    def test_fase1_target_not_reached(self):
        result = check_profit_target(100_000, 105_000, "FASE1")
        assert result.passed is False  # 5% < 8%

    def test_fase1_target_reached(self):
        result = check_profit_target(100_000, 108_000, "FASE1")
        assert result.passed is True  # 8% >= 8%

    def test_fase2_target_reached(self):
        result = check_profit_target(100_000, 105_000, "FASE2")
        assert result.passed is True  # 5% >= 5%

    def test_fase2_target_not_reached(self):
        result = check_profit_target(100_000, 103_000, "FASE2")
        assert result.passed is False  # 3% < 5%

    def test_custom_target(self):
        result = check_profit_target(50_000, 53_000, "FASE1", target_pct=6.0)
        assert result.passed is True  # 6% >= 6%

    def test_negative_profit(self):
        result = check_profit_target(100_000, 95_000, "FASE1")
        assert result.passed is False


class TestWeekendPosition:
    def test_no_positions(self):
        result = check_weekend_position(has_open_positions=False, is_weekend_hold_allowed=False)
        assert result.passed is True

    def test_positions_not_allowed(self):
        result = check_weekend_position(has_open_positions=True, is_weekend_hold_allowed=False)
        assert result.passed is False

    def test_positions_allowed(self):
        result = check_weekend_position(has_open_positions=True, is_weekend_hold_allowed=True)
        assert result.passed is True


class TestContractExpiry:
    def test_not_expired(self):
        future = datetime.now(timezone.utc) + timedelta(days=10)
        result = check_contract_expiry(future)
        assert result.passed is True

    def test_expired(self):
        past = datetime.now(timezone.utc) - timedelta(days=1)
        result = check_contract_expiry(past)
        assert result.passed is False

    def test_just_expired(self):
        now = datetime.now(timezone.utc)
        result = check_contract_expiry(now, now=now)
        assert result.passed is False


class TestPhaseTransition:
    def _make_checks(self, profit_ok=True, daily_ok=True, max_ok=True):
        from app.services.rules_engine import RuleCheckResult

        return (
            RuleCheckResult(passed=profit_ok, rule_name="profit_target", message=""),
            RuleCheckResult(passed=daily_ok, rule_name="daily_drawdown", message=""),
            RuleCheckResult(passed=max_ok, rule_name="max_drawdown", message=""),
        )

    def test_can_advance(self):
        profit, daily, maxdd = self._make_checks()
        result = evaluate_phase_transition("FASE1", profit, daily, maxdd, kyc_approved=True)
        assert result.passed is True

    def test_cannot_advance_no_kyc(self):
        profit, daily, maxdd = self._make_checks()
        result = evaluate_phase_transition("FASE1", profit, daily, maxdd, kyc_approved=False)
        assert result.passed is False
        assert "KYC" in result.message

    def test_cannot_advance_dd_violation(self):
        profit, daily, maxdd = self._make_checks(daily_ok=False)
        result = evaluate_phase_transition("FASE1", profit, daily, maxdd, kyc_approved=True)
        assert result.passed is False
        assert "DD diário" in result.message

    def test_cannot_advance_profit_not_met(self):
        profit, daily, maxdd = self._make_checks(profit_ok=False)
        result = evaluate_phase_transition("FASE1", profit, daily, maxdd, kyc_approved=True)
        assert result.passed is False
        assert "meta" in result.message

    def test_multiple_failures(self):
        profit, daily, maxdd = self._make_checks(profit_ok=False, daily_ok=False)
        result = evaluate_phase_transition("FASE1", profit, daily, maxdd, kyc_approved=False)
        assert result.passed is False


class TestFullAccountCheck:
    def test_healthy_account(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=108_000,
            equity_peak_today=108_000,
            balance=108_000,
        )
        results = run_full_account_check(snapshot, "FASE1")
        assert len(results) == 3
        # DD daily: passed, DD max: passed, profit: passed
        assert all(r.passed for r in results)

    def test_account_with_violation(self):
        snapshot = AccountSnapshot(
            account_size=100_000,
            equity=89_000,
            equity_peak_today=100_000,
            balance=100_000,
        )
        results = run_full_account_check(snapshot, "FASE1")
        dd_max = [r for r in results if r.rule_name == "max_drawdown"][0]
        assert dd_max.passed is False
