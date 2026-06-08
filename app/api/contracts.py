"""
PropDesk OS — Endpoints de contratos / avaliações (Fase 1 / Fase 2).
"""

from datetime import timedelta

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, require_manager_or_admin
from app.core.database import get_db
from app.models.schemas import ContractAudit, ContractCreate, ContractOut

router = APIRouter(prefix="/api/v1/contracts", tags=["Contracts"])


@router.get("")
async def list_contracts(
    trader_id: int | None = None,
    contract_status: str | None = Query(None, alias="status"),
    phase: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    conditions: list[str] = []
    params: list = []
    idx = 1

    if trader_id:
        conditions.append(f"c.trader_id = ${idx}")
        params.append(trader_id)
        idx += 1
    if contract_status:
        conditions.append(f"c.status = ${idx}")
        params.append(contract_status)
        idx += 1
    if phase:
        conditions.append(f"c.phase = ${idx}")
        params.append(phase)
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM contracts c {where}", *params
    )

    rows = await db.fetch(
        f"""
        SELECT c.*, t.name as trader_name
        FROM contracts c
        JOIN traders t ON t.id = c.trader_id
        {where}
        ORDER BY c.created_at DESC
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


@router.get("/{contract_id}", response_model=ContractOut)
async def get_contract(
    contract_id: int,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    row = await db.fetchrow("SELECT * FROM contracts WHERE id = $1", contract_id)
    if not row:
        raise HTTPException(status_code=404, detail="Contrato não encontrado")
    return dict(row)


@router.post("", response_model=ContractOut, status_code=status.HTTP_201_CREATED)
async def create_contract(
    payload: ContractCreate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    trader = await db.fetchrow("SELECT id FROM traders WHERE id = $1", payload.trader_id)
    if not trader:
        raise HTTPException(status_code=404, detail="Trader não encontrado")

    expires_at = f"NOW() + INTERVAL '{payload.duration_days} days'"

    row = await db.fetchrow(
        f"""
        INSERT INTO contracts (
            trader_id, phase, account_size, profit_target_pct,
            dd_daily_limit_pct, dd_max_limit_pct, weekend_hold_allowed,
            expires_at
        ) VALUES ($1,$2,$3,$4,$5,$6,$7, {expires_at})
        RETURNING *
        """,
        payload.trader_id,
        payload.phase,
        payload.account_size,
        payload.profit_target_pct,
        payload.dd_daily_limit_pct,
        payload.dd_max_limit_pct,
        payload.weekend_hold_allowed,
    )
    return dict(row)


@router.patch("/{contract_id}/audit", response_model=ContractOut)
async def audit_contract(
    contract_id: int,
    payload: ContractAudit,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    contract = await db.fetchrow("SELECT * FROM contracts WHERE id = $1", contract_id)
    if not contract:
        raise HTTPException(status_code=404, detail="Contrato não encontrado")

    new_status = payload.new_status.value if payload.new_status else contract["status"]

    row = await db.fetchrow(
        """
        UPDATE contracts
        SET audited_by = $1, audit_notes = $2, audited_at = NOW(), status = $3
        WHERE id = $4
        RETURNING *
        """,
        payload.audited_by,
        payload.audit_notes,
        new_status,
        contract_id,
    )
    return dict(row)


@router.patch("/{contract_id}/status")
async def update_contract_status(
    contract_id: int,
    new_status: str = Query(...),
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    valid = {"active", "passed", "violated_dd_daily", "violated_dd_max", "expired", "cancelled"}
    if new_status not in valid:
        raise HTTPException(status_code=400, detail=f"Status inválido: {new_status}")

    extra = ""
    if new_status in ("passed", "violated_dd_daily", "violated_dd_max", "expired", "cancelled"):
        extra = ", completed_at = NOW()"

    result = await db.execute(
        f"UPDATE contracts SET status = $1{extra} WHERE id = $2",
        new_status,
        contract_id,
    )
    if result == "UPDATE 0":
        raise HTTPException(status_code=404, detail="Contrato não encontrado")

    return {"contract_id": contract_id, "status": new_status}
