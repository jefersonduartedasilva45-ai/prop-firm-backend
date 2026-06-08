"""
Trader lookup service.

Extracts the repeated pattern of looking up a trader by email
and formatting their context string for the AI prompt.
"""

from typing import Optional

import asyncpg


async def find_trader_by_email(
    conn: asyncpg.Connection, email: str
) -> Optional[asyncpg.Record]:
    """Look up a trader by their email address."""
    return await conn.fetchrow(
        "SELECT id, name, phase, account_size, kyc_status"
        " FROM traders WHERE email = $1",
        email,
    )


def format_trader_context(trader: Optional[asyncpg.Record]) -> str:
    """Build the AI context string for a trader (or empty if not found)."""
    if not trader:
        return ""
    return (
        f"\nContexto do trader no sistema:\n"
        f"- ID: {trader['id']}\n"
        f"- Nome: {trader['name']}\n"
        f"- Fase atual: {trader['phase']}\n"
        f"- Tamanho da conta: ${trader['account_size']:,.0f}\n"
        f"- Status KYC: {trader['kyc_status']}\n"
    )
