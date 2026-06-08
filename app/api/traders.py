"""
PropDesk OS — CRUD de Traders.
"""

import math

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, require_manager_or_admin
from app.core.database import get_db
from app.models.schemas import (
    TraderCreate,
    TraderKYCUpdate,
    TraderOut,
    TraderPhaseUpdate,
    TraderUpdate,
)

router = APIRouter(prefix="/api/v1/traders", tags=["Traders"])


@router.get("")
async def list_traders(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    phase: str | None = None,
    kyc_status: str | None = None,
    search: str | None = None,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    conditions: list[str] = []
    params: list = []
    idx = 1

    if phase:
        conditions.append(f"phase = ${idx}")
        params.append(phase)
        idx += 1
    if kyc_status:
        conditions.append(f"kyc_status = ${idx}")
        params.append(kyc_status)
        idx += 1
    if search:
        conditions.append(f"(name ILIKE ${idx} OR email ILIKE ${idx})")
        params.append(f"%{search}%")
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    total = await db.fetchval(f"SELECT COUNT(*) FROM traders {where}", *params)
    offset = (page - 1) * per_page

    rows = await db.fetch(
        f"""
        SELECT * FROM traders {where}
        ORDER BY created_at DESC
        LIMIT ${idx} OFFSET ${idx + 1}
        """,
        *params,
        per_page,
        offset,
    )

    return {
        "items": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": math.ceil(total / per_page) if total else 0,
    }


@router.get("/{trader_id}", response_model=TraderOut)
async def get_trader(
    trader_id: int,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    row = await db.fetchrow("SELECT * FROM traders WHERE id = $1", trader_id)
    if not row:
        raise HTTPException(status_code=404, detail="Trader não encontrado")
    return dict(row)


@router.post("", response_model=TraderOut, status_code=status.HTTP_201_CREATED)
async def create_trader(
    payload: TraderCreate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    existing = await db.fetchrow(
        "SELECT id FROM traders WHERE email = $1", payload.email
    )
    if existing:
        raise HTTPException(status_code=409, detail="E-mail já cadastrado")

    row = await db.fetchrow(
        """
        INSERT INTO traders (name, email, phone, document_cpf, country,
                             account_size, account_currency, account_number, notes)
        VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
        RETURNING *
        """,
        payload.name,
        payload.email,
        payload.phone,
        payload.document_cpf,
        payload.country,
        payload.account_size,
        payload.account_currency,
        payload.account_number,
        payload.notes,
    )
    return dict(row)


@router.put("/{trader_id}", response_model=TraderOut)
async def update_trader(
    trader_id: int,
    payload: TraderUpdate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    existing = await db.fetchrow("SELECT id FROM traders WHERE id = $1", trader_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Trader não encontrado")

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar")

    set_parts = []
    params = []
    for i, (key, val) in enumerate(updates.items(), start=1):
        set_parts.append(f"{key} = ${i}")
        params.append(val)

    params.append(trader_id)
    row = await db.fetchrow(
        f"UPDATE traders SET {', '.join(set_parts)} WHERE id = ${len(params)} RETURNING *",
        *params,
    )
    return dict(row)


@router.patch("/{trader_id}/phase", response_model=TraderOut)
async def update_trader_phase(
    trader_id: int,
    payload: TraderPhaseUpdate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    row = await db.fetchrow(
        "UPDATE traders SET phase = $1 WHERE id = $2 RETURNING *",
        payload.phase.value,
        trader_id,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Trader não encontrado")
    return dict(row)


@router.patch("/{trader_id}/kyc", response_model=TraderOut)
async def update_trader_kyc(
    trader_id: int,
    payload: TraderKYCUpdate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    extra_fields = ""
    params = [payload.kyc_status.value, trader_id]

    if payload.kyc_status == "approved":
        extra_fields = ", kyc_approved_at = NOW()"
    elif payload.kyc_status == "pending_review":
        extra_fields = ", kyc_submitted_at = NOW()"

    if payload.kyc_reviewer:
        extra_fields += f", kyc_reviewer = ${len(params) + 1}"
        params.append(payload.kyc_reviewer)

    row = await db.fetchrow(
        f"UPDATE traders SET kyc_status = $1{extra_fields} WHERE id = $2 RETURNING *",
        *params,
    )
    if not row:
        raise HTTPException(status_code=404, detail="Trader não encontrado")
    return dict(row)


@router.delete("/{trader_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_trader(
    trader_id: int,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    result = await db.execute("DELETE FROM traders WHERE id = $1", trader_id)
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Trader não encontrado")
