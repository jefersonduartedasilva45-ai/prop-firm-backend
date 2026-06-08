"""
PropDesk OS — Dashboard e alertas do gestor.
"""

from datetime import date

import asyncpg
from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.database import get_db

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard"])


@router.get("/summary")
async def get_dashboard_summary(
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    total = await db.fetchval("SELECT COUNT(*) FROM traders")
    fase1 = await db.fetchval("SELECT COUNT(*) FROM traders WHERE phase = 'FASE1'")
    fase2 = await db.fetchval("SELECT COUNT(*) FROM traders WHERE phase = 'FASE2'")
    suspended = await db.fetchval(
        "SELECT COUNT(*) FROM traders WHERE phase = 'SUSPENDED'"
    )
    disqualified = await db.fetchval(
        "SELECT COUNT(*) FROM traders WHERE phase = 'DISQUALIFIED'"
    )
    pending_payouts = await db.fetchval(
        "SELECT COUNT(*) FROM payout_requests WHERE status = 'pending'"
    )
    pending_kyc = await db.fetchval(
        "SELECT COUNT(*) FROM traders WHERE kyc_status = 'pending_review'"
    )
    violations_24h = await db.fetchval(
        "SELECT COUNT(*) FROM dd_violations WHERE occurred_at >= NOW() - INTERVAL '24 hours'"
    )
    expiring = await db.fetchval(
        """
        SELECT COUNT(*) FROM contracts
        WHERE status = 'active'
          AND expires_at BETWEEN NOW() AND NOW() + INTERVAL '48 hours'
        """
    )

    return {
        "date": date.today().isoformat(),
        "total_traders": total,
        "active_fase1": fase1,
        "active_fase2": fase2,
        "suspended": suspended,
        "disqualified": disqualified,
        "pending_payouts": pending_payouts,
        "pending_kyc": pending_kyc,
        "violations_24h": violations_24h,
        "expiring_contracts_48h": expiring,
    }


@router.get("/alerts")
async def get_daily_alerts(
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    today = date.today()

    payouts = await db.fetch(
        """
        SELECT t.id as trader_id, t.name, pr.amount, pr.requested_at
        FROM payout_requests pr
        JOIN traders t ON t.id = pr.trader_id
        WHERE pr.requested_at::date = $1 AND pr.status = 'pending'
        ORDER BY pr.requested_at DESC
        """,
        today,
    )

    violations = await db.fetch(
        """
        SELECT t.id as trader_id, t.name, t.phase, v.violation_type,
               v.amount_breached, v.occurred_at
        FROM dd_violations v
        JOIN traders t ON t.id = v.trader_id
        WHERE v.occurred_at >= NOW() - INTERVAL '24 hours'
        ORDER BY v.occurred_at DESC
        """
    )

    expiring = await db.fetch(
        """
        SELECT t.id as trader_id, t.name, t.phase, c.expires_at,
               c.profit_current_pct, c.profit_target_pct
        FROM contracts c
        JOIN traders t ON t.id = c.trader_id
        WHERE c.expires_at BETWEEN NOW() AND NOW() + INTERVAL '48 hours'
          AND c.status = 'active'
        ORDER BY c.expires_at ASC
        """
    )

    kyc_pending = await db.fetch(
        """
        SELECT id, name, kyc_submitted_at
        FROM traders
        WHERE kyc_status = 'pending_review'
        """
    )

    return {
        "date": today.isoformat(),
        "payouts_today": [dict(r) for r in payouts],
        "dd_violations_24h": [dict(r) for r in violations],
        "expiring_contracts_48h": [dict(r) for r in expiring],
        "kyc_pending_review": [dict(r) for r in kyc_pending],
        "summary": {
            "total_critical": len(violations) + len(payouts),
            "total_high": len(expiring),
            "kyc_queue": len(kyc_pending),
        },
    }
