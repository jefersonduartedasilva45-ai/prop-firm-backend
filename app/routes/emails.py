"""
Email processing routes.

Refactored from the monolithic file — now uses shared utilities
for AI parsing, DB helpers, and task creation.
"""

import asyncpg
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException

from app.constants import CLASSIFIER_SYSTEM_PROMPT
from app.models import ApproveEmailRequest, EmailAnalysisResult, InboundEmail
from app.services.email_service import send_email_reply
from app.services.task_service import create_task_from_email
from app.services.trader_service import find_trader_by_email, format_trader_context
from app.utils.ai_helpers import call_ai_classifier, parse_ai_json_response
from app.utils.db_helpers import get_db, records_to_dicts
from app.utils.query_helpers import priority_order_clause

router = APIRouter(prefix="/api/v1/emails", tags=["emails"])


@router.post("/inbound", response_model=dict)
async def process_inbound_email(
    email: InboundEmail,
    background_tasks: BackgroundTasks,
    db: asyncpg.Connection = Depends(get_db),
):
    """
    Webhook principal. Recebe e-mail bruto (via Gmail Push / Outlook webhook),
    aciona IA para classificação + geração de resposta, persiste no banco
    e decide automaticamente se envia ou coloca na fila de aprovação humana.
    """
    # 1) Lookup trader (shared service)
    trader = await find_trader_by_email(db, str(email.sender))
    trader_context = format_trader_context(trader)

    # 2) Call AI (shared utility)
    user_message = (
        f"Assunto: {email.subject}\n\nCorpo do e-mail:\n{email.body}\n{trader_context}"
    )
    raw_text = call_ai_classifier(CLASSIFIER_SYSTEM_PROMPT, user_message)
    analysis = parse_ai_json_response(raw_text, EmailAnalysisResult)

    # 3) Persist email + analysis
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

    # 4) Create task if needed (shared service)
    if analysis.create_task and analysis.task_description:
        await create_task_from_email(
            db,
            description=analysis.task_description,
            email_id=email_id,
            category=analysis.category.value,
            trader_id=trader["id"] if trader else None,
            priority=analysis.task_priority,
        )

    # 5) Auto-send if confidence is high
    if not analysis.requires_human_review and analysis.confidence_score >= 0.90:
        background_tasks.add_task(
            send_email_reply,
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


@router.post("/{email_id}/approve")
async def approve_and_send(
    email_id: int,
    payload: ApproveEmailRequest,
    background_tasks: BackgroundTasks,
    db: asyncpg.Connection = Depends(get_db),
):
    """Gestor aprova (ou edita) o rascunho da IA e dispara o envio."""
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
        SET status = 'sent',
            final_reply = $1,
            approved_by = $2,
            approved_at = NOW()
        WHERE id = $3
        """,
        payload.final_reply,
        payload.approved_by,
        email_id,
    )

    background_tasks.add_task(
        send_email_reply,
        recipient=row["sender"],
        subject=f"Re: {row['subject']}",
        body=payload.final_reply,
        email_id=email_id,
    )

    return {"status": "sent", "email_id": email_id}


@router.get("/queue")
async def get_email_queue(db: asyncpg.Connection = Depends(get_db)):
    """E-mails pendentes de aprovação humana, ordenados por urgência."""
    urgency_order = priority_order_clause("e.urgency")
    rows = await db.fetch(
        f"""
        SELECT e.id, e.sender, e.subject, e.received_at,
               e.category, e.urgency, e.confidence_score,
               e.draft_reply, e.ai_reasoning,
               t.name as trader_name, t.phase as trader_phase
        FROM emails e
        LEFT JOIN traders t ON t.id = e.trader_id
        WHERE e.status IN ('pending_review', 'auto_queued')
        ORDER BY
          {urgency_order},
          e.received_at DESC
        LIMIT 50
        """,
    )
    return records_to_dicts(rows)
