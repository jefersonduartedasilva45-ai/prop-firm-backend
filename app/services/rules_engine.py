"""
PropDesk OS — Motor de regras de trading.

Valida drawdown diário, drawdown máximo (trailing), metas de lucro,
posições no fim de semana, e transição de fases.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from app.core.config import settings


@dataclass
class AccountSnapshot:
    account_size: float
    equity: float
    equity_peak_today: float
    balance: float
    dd_daily_limit_pct: float = settings.dd_daily_limit_pct
    dd_max_limit_pct: float = settings.dd_max_limit_pct


@dataclass
class RuleCheckResult:
    passed: bool
    rule_name: str
    message: str
    value: Optional[float] = None
    limit: Optional[float] = None


def check_daily_drawdown(snapshot: AccountSnapshot) -> RuleCheckResult:
    """
    DD diário: perda máxima de X% do equity de pico do dia.
    Ex: conta 100K, pico 103K → limite = 103K * 5% = $5.150
    """
    limit_amount = snapshot.equity_peak_today * (snapshot.dd_daily_limit_pct / 100)
    loss = snapshot.equity_peak_today - snapshot.equity
    pct_used = (loss / snapshot.equity_peak_today * 100) if snapshot.equity_peak_today else 0

    violated = loss > 0 and loss >= limit_amount

    return RuleCheckResult(
        passed=not violated,
        rule_name="daily_drawdown",
        message=(
            f"DD diário: perda ${loss:,.2f} de limite ${limit_amount:,.2f} "
            f"({pct_used:.2f}% de {snapshot.dd_daily_limit_pct}%)"
        ),
        value=pct_used,
        limit=snapshot.dd_daily_limit_pct,
    )


def check_max_drawdown(snapshot: AccountSnapshot) -> RuleCheckResult:
    """
    DD máximo (trailing): perda acumulada máxima de X% do saldo inicial.
    Ex: conta 100K → perda máxima = $10.000
    """
    limit_amount = snapshot.account_size * (snapshot.dd_max_limit_pct / 100)
    total_loss = snapshot.account_size - snapshot.equity
    pct_used = (total_loss / snapshot.account_size * 100) if snapshot.account_size else 0

    violated = total_loss > 0 and total_loss >= limit_amount

    return RuleCheckResult(
        passed=not violated,
        rule_name="max_drawdown",
        message=(
            f"DD máximo: perda acumulada ${total_loss:,.2f} de limite ${limit_amount:,.2f} "
            f"({pct_used:.2f}% de {snapshot.dd_max_limit_pct}%)"
        ),
        value=pct_used,
        limit=snapshot.dd_max_limit_pct,
    )


def check_profit_target(
    account_size: float,
    current_equity: float,
    phase: str,
    target_pct: float | None = None,
) -> RuleCheckResult:
    """
    Verifica se a meta de lucro foi atingida.
    Fase 1: 8%, Fase 2: 5% (ou custom).
    """
    if target_pct is None:
        target_pct = (
            settings.phase1_profit_target_pct
            if phase == "FASE1"
            else settings.phase2_profit_target_pct
        )

    target_amount = account_size * (target_pct / 100)
    profit = current_equity - account_size
    pct_achieved = (profit / account_size * 100) if account_size else 0

    reached = profit >= target_amount

    return RuleCheckResult(
        passed=reached,
        rule_name="profit_target",
        message=(
            f"Meta: lucro ${profit:,.2f} / ${target_amount:,.2f} "
            f"({pct_achieved:.2f}% de {target_pct}%)"
        ),
        value=pct_achieved,
        limit=target_pct,
    )


def check_weekend_position(
    has_open_positions: bool, is_weekend_hold_allowed: bool
) -> RuleCheckResult:
    """Posições abertas no fim de semana são proibidas por padrão."""
    if is_weekend_hold_allowed:
        return RuleCheckResult(
            passed=True,
            rule_name="weekend_position",
            message="Manter posições no fim de semana permitido para esta conta",
        )

    return RuleCheckResult(
        passed=not has_open_positions,
        rule_name="weekend_position",
        message=(
            "Posições abertas no fim de semana: VIOLAÇÃO"
            if has_open_positions
            else "Sem posições abertas no fim de semana"
        ),
    )


def check_contract_expiry(
    expires_at: datetime,
    now: datetime | None = None,
) -> RuleCheckResult:
    """Verifica se o contrato expirou."""
    if now is None:
        now = datetime.now(timezone.utc)

    expired = now >= expires_at
    remaining = expires_at - now

    return RuleCheckResult(
        passed=not expired,
        rule_name="contract_expiry",
        message=(
            f"Contrato expirado em {expires_at.isoformat()}"
            if expired
            else f"Contrato válido — expira em {remaining.days}d {remaining.seconds // 3600}h"
        ),
    )


def evaluate_phase_transition(
    phase: str,
    profit_check: RuleCheckResult,
    daily_dd_check: RuleCheckResult,
    max_dd_check: RuleCheckResult,
    kyc_approved: bool,
) -> RuleCheckResult:
    """
    Avalia se o trader pode avançar de fase.
    Requisitos: meta atingida + sem violações de DD + KYC aprovado.
    """
    can_advance = (
        profit_check.passed
        and daily_dd_check.passed
        and max_dd_check.passed
        and kyc_approved
    )

    reasons = []
    if not profit_check.passed:
        reasons.append("meta não atingida")
    if not daily_dd_check.passed:
        reasons.append("violação DD diário")
    if not max_dd_check.passed:
        reasons.append("violação DD máximo")
    if not kyc_approved:
        reasons.append("KYC não aprovado")

    if can_advance:
        next_phase = "FASE2" if phase == "FASE1" else "FUNDED"
        msg = f"Trader apto para avançar: {phase} → {next_phase}"
    else:
        msg = f"Trader NÃO pode avançar de {phase}: {', '.join(reasons)}"

    return RuleCheckResult(passed=can_advance, rule_name="phase_transition", message=msg)


def run_full_account_check(
    snapshot: AccountSnapshot,
    phase: str,
    target_pct: float | None = None,
) -> list[RuleCheckResult]:
    """Executa todas as verificações de regras em uma conta."""
    return [
        check_daily_drawdown(snapshot),
        check_max_drawdown(snapshot),
        check_profit_target(snapshot.account_size, snapshot.equity, phase, target_pct),
    ]
