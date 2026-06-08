"""
PropDesk OS — Endpoints de solicitações de payout (saque).
"""

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, require_manager_or_admin
from app.core.database import get_db
from app.models.schemas import PayoutCreate, PayoutOut, PayoutReview

router = APIRouter(prefix="/api/v1/payouts", tags=["Payouts"])


@router.get("")
async def list_payouts(
    trader_id: int | None = None,
    payout_status: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    conditions: list[str] = []
    params: list = []
    idx = 1

    if trader_id:
        conditions.append(f"p.trader_id = ${idx}")
        params.append(trader_id)
        idx += 1
    if payout_status:
        conditions.append(f"p.status = ${idx}")
        params.append(payout_status)
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    total = await db.fetchval(
        f"SELECT COUNT(*) FROM payout_requests p {where}", *params
    )

    rows = await db.fetch(
        f"""
        SELECT p.*, t.name as trader_name
        FROM payout_requests p
        JOIN traders t ON t.id = p.trader_id
        {where}
        ORDER BY p.requested_at DESC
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


@router.get("/{payout_id}", response_model=PayoutOut)
async def get_payout(
    payout_id: int,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    row = await db.fetchrow("SELECT * FROM payout_requests WHERE id = $1", payout_id)
    if not row:
        raise HTTPException(status_code=404, detail="Payout não encontrado")
    return dict(row)


@router.post("", response_model=PayoutOut, status_code=status.HTTP_201_CREATED)
async def create_payout(
    payload: PayoutCreate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    trader = await db.fetchrow(
        "SELECT id, phase, kyc_status FROM traders WHERE id = $1",
        payload.trader_id,
    )
    if not trader:
        raise HTTPException(status_code=404, detail="Trader não encontrado")

    if trader["kyc_status"] != "approved":
        raise HTTPException(
            status_code=400,
            detail="KYC do trader precisa estar aprovado para solicitar payout",
        )

    row = await db.fetchrow(
        """
        INSERT INTO payout_requests (
            trader_id, contract_id, amount, currency, method,
            pix_key, wallet_address, notes
        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8)
        RETURNING *
        """,
        payload.trader_id,
        payload.contract_id,
        payload.amount,
        payload.currency,
        payload.method.value,
        payload.pix_key,
        payload.wallet_address,
        payload.notes,
    )
    return dict(row)


@router.patch("/{payout_id}/review", response_model=PayoutOut)
async def review_payout(
    payout_id: int,
    payload: PayoutReview,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    payout = await db.fetchrow(
        "SELECT * FROM payout_requests WHERE id = $1", payout_id
    )
    if not payout:
        raise HTTPException(status_code=404, detail="Payout não encontrado")

    extra = ""
    if payload.status.value == "paid":
        extra = ", paid_at = NOW()"

    row = await db.fetchrow(
        f"""
        UPDATE payout_requests
        SET status = $1, reviewed_by = $2, reviewed_at = NOW(),
            rejection_reason = $3, notes = COALESCE($4, notes){extra}
        WHERE id = $5
        RETURNING *
        """,
        payload.status.value,
        payload.reviewed_by,
        payload.rejection_reason,
        payload.notes,
        payout_id,
    )
    return dict(row)
