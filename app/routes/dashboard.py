"""
Dashboard routes — daily alerts for the manager.
"""

from datetime import date

import asyncpg
from fastapi import APIRouter, Depends

from app.utils.db_helpers import get_db, records_to_dicts

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])


@router.get("/alerts")
async def get_daily_alerts(db: asyncpg.Connection = Depends(get_db)):
    """Retorna alertas críticos para o painel matinal do gestor."""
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
        """,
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
        """,
    )

    kyc_pending = await db.fetch(
        "SELECT id, name, kyc_submitted_at FROM traders"
        " WHERE kyc_status = 'pending_review'"
    )

    return {
        "date": today.isoformat(),
        "payouts_today": records_to_dicts(payouts),
        "dd_violations_24h": records_to_dicts(violations),
        "expiring_contracts_48h": records_to_dicts(expiring),
        "kyc_pending_review": records_to_dicts(kyc_pending),
        "summary": {
            "total_critical": len(violations) + len(payouts),
            "total_high": len(expiring),
            "kyc_queue": len(kyc_pending),
        },
    }
