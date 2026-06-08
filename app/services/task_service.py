"""
Task creation service.

Extracts the duplicated task insertion logic into a reusable function
that can be called from any endpoint or background job.
"""

from datetime import date
from typing import Optional

import asyncpg

from app.models import TaskPriority


async def create_task_from_email(
    conn: asyncpg.Connection,
    *,
    description: str,
    email_id: int,
    category: str,
    trader_id: Optional[int],
    priority: Optional[TaskPriority] = None,
    due_date: Optional[date] = None,
) -> int:
    """Create a task linked to an email analysis.

    Returns the new task ID.
    """
    task_id = await conn.fetchval(
        """
        INSERT INTO tasks (
            title, description, priority, due_date,
            category, trader_id, source_email_id
        ) VALUES ($1, $2, $3, $4, $5, $6, $7)
        RETURNING id
        """,
        description[:120],
        f"Criado automaticamente a partir do e-mail #{email_id}",
        priority.value if priority else "medium",
        due_date or date.today(),
        category,
        trader_id,
        email_id,
    )
    return task_id
