"""
Email sending service.

Extracts the send_auto_reply logic into a reusable service that uses
the shared connection pool instead of creating ad-hoc connections.
"""

import smtplib
from email.mime.text import MIMEText

from app.config import FROM_ADDRESS, SMTP_HOST, SMTP_PASS, SMTP_PORT, SMTP_USER
from app.utils.db_helpers import get_db_pool


async def send_email_reply(
    recipient: str, subject: str, body: str, email_id: int
) -> None:
    """Send an email reply and mark it as sent in the database.

    Uses the shared DB pool instead of creating a standalone connection
    (previously duplicated connection management pattern).
    """
    if not SMTP_USER:
        print(f"[MOCK] Enviaria e-mail para {recipient}: {subject}")
    else:
        msg = MIMEText(body, "html", "utf-8")
        msg["Subject"] = subject
        msg["From"] = FROM_ADDRESS
        msg["To"] = recipient

        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASS)
            server.send_message(msg)

    # Update status using shared pool (no ad-hoc connection)
    pool = await get_db_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            "UPDATE emails SET status = 'sent', sent_at = NOW() WHERE id = $1",
            email_id,
        )
