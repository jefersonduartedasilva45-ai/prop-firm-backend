"""
PropDesk OS — Endpoints de processamento de e-mails com IA.
"""

import json
import re

import asyncpg
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from app.api.deps import get_current_user, require_manager_or_admin
from app.core.database import get_db
from app.models.schemas import ApproveEmailRequest, EmailAnalysisResult, InboundEmail
from app.services.email_ai import analyze_email, send_auto_reply

router = APIRouter(prefix="/api/v1/emails", tags=["Emails"])


@router.post("/inbound")
async def process_inbound_email(
    email: InboundEmail,
    background_tasks: BackgroundTasks,
    db: asyncpg.Connection = Depends(get_db),
):
    trader = await db.fetchrow(
        "SELECT id, name, phase, account_size, kyc_status FROM traders WHERE email = $1",
        str(email.sender),
    )

    analysis = await analyze_email(email, trader)

    email_id = await db.fetchval(
        """
        INSERT INTO emails (
            message_id, sender, subject, body, received_at,
            category, urgency, confidence_score, draft_reply,
            requires_human_review, trader_id, ai_reasoning, status
        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13)
        RETURNING id
        """,
        email.message_id,
        str(email.sender),
        email.subject,
        email.body,
        email.received_at,
        analysis.category.value,
        analysis.urgency.value,
        analysis.confidence_score,
        analysis.draft_reply,
        analysis.requires_human_review,
        trader["id"] if trader else None,
        analysis.reasoning,
        "pending_review" if analysis.requires_human_review else "auto_queued",
    )

    if analysis.create_task and analysis.task_description:
        from datetime import date as date_cls

        await db.execute(
            """
            INSERT INTO tasks (
                title, description, priority, due_date,
                category, trader_id, source_email_id
            ) VALUES ($1,$2,$3,$4,$5,$6,$7)
            """,
            analysis.task_description[:120],
            f"Criado automaticamente a partir do e-mail #{email_id}",
            analysis.task_priority.value if analysis.task_priority else "medium",
            date_cls.today(),
            analysis.category.value,
            trader["id"] if trader else None,
            email_id,
        )

    if not analysis.requires_human_review and analysis.confidence_score >= 0.90:
        background_tasks.add_task(
            send_auto_reply,
            recipient=str(email.sender),
            subject=f"Re: {email.subject}",
            body=analysis.draft_reply,
            email_id=email_id,
        )
        action = "auto_sent"
    else:
        action = "queued_for_review"

    return {
        "email_id": email_id,
        "action": action,
        "category": analysis.category.value,
        "urgency": analysis.urgency.value,
        "confidence": analysis.confidence_score,
        "requires_review": analysis.requires_human_review,
        "task_created": analysis.create_task,
    }


@router.get("/queue")
async def get_email_queue(
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    rows = await db.fetch(
        """
        SELECT e.id, e.sender, e.subject, e.received_at,
               e.category, e.urgency, e.confidence_score,
               e.draft_reply, e.ai_reasoning,
               t.name as trader_name, t.phase as trader_phase
        FROM emails e
        LEFT JOIN traders t ON t.id = e.trader_id
        WHERE e.status IN ('pending_review', 'auto_queued')
        ORDER BY
            CASE e.urgency
                WHEN 'critical' THEN 0
                WHEN 'high' THEN 1
                WHEN 'medium' THEN 2
                WHEN 'low' THEN 3
            END,
            e.received_at DESC
        LIMIT 50
        """
    )
    return [dict(r) for r in rows]


@router.post("/{email_id}/approve")
async def approve_and_send(
    email_id: int,
    payload: ApproveEmailRequest,
    background_tasks: BackgroundTasks,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    row = await db.fetchrow(
        "SELECT sender, subject, status FROM emails WHERE id = $1", email_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="E-mail não encontrado")
    if row["status"] in ("sent", "rejected"):
        raise HTTPException(status_code=409, detail=f"E-mail já foi {row['status']}")

    await db.execute(
        """
        UPDATE emails
        SET status = 'sent', final_reply = $1, approved_by = $2, approved_at = NOW()
        WHERE id = $3
        """,
        payload.final_reply,
        payload.approved_by,
        email_id,
    )

    background_tasks.add_task(
        send_auto_reply,
        recipient=row["sender"],
        subject=f"Re: {row['subject']}",
        body=payload.final_reply,
        email_id=email_id,
    )

    return {"status": "sent", "email_id": email_id}


@router.get("")
async def list_emails(
    email_status: str | None = Query(None, alias="status"),
    category: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    conditions: list[str] = []
    params: list = []
    idx = 1

    if email_status:
        conditions.append(f"e.status = ${idx}")
        params.append(email_status)
        idx += 1
    if category:
        conditions.append(f"e.category = ${idx}")
        params.append(category)
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    total = await db.fetchval(f"SELECT COUNT(*) FROM emails e {where}", *params)

    rows = await db.fetch(
        f"""
        SELECT e.*, t.name as trader_name
        FROM emails e
        LEFT JOIN traders t ON t.id = e.trader_id
        {where}
        ORDER BY e.received_at DESC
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
