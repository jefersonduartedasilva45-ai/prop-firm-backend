"""
PropDesk OS — Serviço de IA para processamento de e-mails.
"""

import json
import os
import re
import smtplib
from email.mime.text import MIMEText
from typing import Optional

import asyncpg

from app.core.config import settings
from app.models.schemas import EmailAnalysisResult, InboundEmail

MESA_RULES = """
=== REGRAS DA MESA PROPRIETÁRIA ===

DRAWDOWN DIÁRIO:
- Limite: 5% do equity de pico do dia (não do saldo inicial)
- Violação: encerramento automático e irreversível da conta

DRAWDOWN MÁXIMO (TRAILING):
- Limite: 10% do saldo inicial da conta
- Calculado sobre saldo inicial, não sobre equity atual

META DE LUCRO:
- Fase 1: 8% do saldo inicial (30 dias)
- Fase 2: 5% do saldo inicial (60 dias)

POSIÇÕES:
- Proibido manter posições abertas durante o final de semana
- Fechamento obrigatório: sexta-feira 17:00 EST

PAYOUTS (SAQUES):
- Prazo: 2-3 dias úteis após aprovação
- Requer: meta atingida + auditoria ok + KYC aprovado
- Métodos: PIX, Wire Transfer, USDT

KYC:
- Documentos: RG/CNH + CPF + comprovante de residência + selfie
- Prazo de análise: 1-2 dias úteis
"""

CLASSIFIER_SYSTEM_PROMPT = f"""
Você é o sistema de IA interno de uma Mesa Proprietária de Trading (Prop Firm).
Analise e-mails de traders, classifique e gere respostas baseadas nas regras da mesa.

{MESA_RULES}

Retorne APENAS um JSON válido com esta estrutura:
{{
  "category": "<VIOLACAO-DD|PAYOUT|KYC-DOCS|SLIPPAGE|REGRAS-FAQ|CONTRATO-FASE|DISPUTA|OUTRO>",
  "urgency": "<critical|high|medium|low>",
  "trader_id": "<id ou null>",
  "confidence_score": <0.0 a 1.0>,
  "reasoning": "<raciocínio resumido>",
  "draft_reply": "<resposta em português>",
  "requires_human_review": <true/false>,
  "create_task": <true/false>,
  "task_description": "<descrição ou null>",
  "task_priority": "<critical|high|medium|low ou null>"
}}
"""


async def analyze_email(
    email: InboundEmail,
    trader: Optional[dict] = None,
) -> EmailAnalysisResult:
    """Usa a API Anthropic para classificar e-mail e gerar resposta."""
    try:
        import anthropic
    except ImportError:
        raise RuntimeError("anthropic package not installed")

    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY não configurada")

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    trader_context = ""
    if trader:
        trader_context = (
            f"\nContexto do trader:\n"
            f"- ID: {trader['id']}\n"
            f"- Nome: {trader['name']}\n"
            f"- Fase: {trader['phase']}\n"
            f"- Conta: ${trader['account_size']:,.0f}\n"
            f"- KYC: {trader['kyc_status']}\n"
        )

    user_message = (
        f"Assunto: {email.subject}\n\n"
        f"Corpo do e-mail:\n{email.body}\n"
        f"{trader_context}"
    )

    ai_response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1500,
        system=CLASSIFIER_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
    )

    raw_json = ai_response.content[0].text.strip()
    raw_json = re.sub(r"^```json\s*|\s*```$", "", raw_json, flags=re.MULTILINE)

    return EmailAnalysisResult(**json.loads(raw_json))


async def send_auto_reply(
    recipient: str, subject: str, body: str, email_id: int
) -> None:
    """Envia resposta via SMTP."""
    if not settings.smtp_user:
        print(f"[MOCK] Enviaria e-mail para {recipient}: {subject}")
        return

    msg = MIMEText(body, "html", "utf-8")
    msg["Subject"] = subject
    msg["From"] = settings.from_address or settings.smtp_user
    msg["To"] = recipient

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_pass)
        server.send_message(msg)

    conn = await asyncpg.connect(settings.database_url)
    try:
        await conn.execute(
            "UPDATE emails SET status = 'sent', sent_at = NOW() WHERE id = $1",
            email_id,
        )
    finally:
        await conn.close()
