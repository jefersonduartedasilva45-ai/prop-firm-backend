"""
PropDesk OS — Endpoints de violações de drawdown.
"""

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, require_manager_or_admin
from app.core.database import get_db
from app.models.schemas import ViolationCreate, ViolationOut

router = APIRouter(prefix="/api/v1/violations", tags=["DD Violations"])


@router.get("")
async def list_violations(
    trader_id: int | None = None,
    violation_type: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    conditions: list[str] = []
    params: list = []
    idx = 1

    if trader_id:
        conditions.append(f"v.trader_id = ${idx}")
        params.append(trader_id)
        idx += 1
    if violation_type:
        conditions.append(f"v.violation_type = ${idx}")
        params.append(violation_type)
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM dd_violations v {where}", *params
    )

    rows = await db.fetch(
        f"""
        SELECT v.*, t.name as trader_name, t.phase as trader_phase
        FROM dd_violations v
        JOIN traders t ON t.id = v.trader_id
        {where}
        ORDER BY v.occurred_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *params,
        per_page,
        (page - 1) * per_page,
    )

    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


@router.get("/{violation_id}", response_model=ViolationOut)
async def get_violation(
    violation_id: int,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    row = await db.fetchrow("SELECT * FROM dd_violations WHERE id = $1", violation_id)
    if not row:
        raise HTTPException(status_code=404, detail="Violação não encontrada")
    return dict(row)


@router.post("", response_model=ViolationOut, status_code=status.HTTP_201_CREATED)
async def create_violation(
    payload: ViolationCreate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    trader = await db.fetchrow("SELECT id FROM traders WHERE id = $1", payload.trader_id)
    if not trader:
        raise HTTPException(status_code=404, detail="Trader não encontrado")

    row = await db.fetchrow(
        """
        INSERT INTO dd_violations (
            trader_id, contract_id, violation_type,
            equity_at_violation, equity_peak, amount_breached,
            pct_breached, auto_closed, platform_ref
        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
        RETURNING *
        """,
        payload.trader_id,
        payload.contract_id,
        payload.violation_type.value,
        payload.equity_at_violation,
        payload.equity_peak,
        payload.amount_breached,
        payload.pct_breached,
        payload.auto_closed,
        payload.platform_ref,
    )

    if payload.auto_closed:
        status_val = (
            "violated_dd_daily"
            if payload.violation_type.value == "daily"
            else "violated_dd_max"
        )
        if payload.contract_id:
            await db.execute(
                "UPDATE contracts SET status = $1, completed_at = NOW() WHERE id = $2",
                status_val,
                payload.contract_id,
            )
        await db.execute(
            "UPDATE traders SET phase = 'DISQUALIFIED' WHERE id = $1",
            payload.trader_id,
        )

    return dict(row)
