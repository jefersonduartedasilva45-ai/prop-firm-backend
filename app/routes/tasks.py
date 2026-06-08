"""
Task/agenda routes.
"""

import asyncpg
from fastapi import APIRouter, Depends

from app.utils.db_helpers import get_db, records_to_dicts
from app.utils.query_helpers import priority_order_clause

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.get("/week")
async def get_weekly_tasks(db: asyncpg.Connection = Depends(get_db)):
    """Retorna tarefas da semana com ordenação por calendário de mercado."""
    task_priority_order = priority_order_clause("t.priority")
    tasks = await db.fetch(
        f"""
        SELECT t.*, tr.name as trader_name, me.event_name, me.impact_level
        FROM tasks t
        LEFT JOIN traders tr ON tr.id = t.trader_id
        LEFT JOIN market_events me ON me.event_date = t.due_date
        WHERE t.due_date BETWEEN CURRENT_DATE AND CURRENT_DATE + 6
          AND t.status != 'cancelled'
        ORDER BY
          CASE WHEN me.impact_level = 'high' THEN 0 ELSE 1 END,
          {task_priority_order},
          t.due_date,
          t.created_at
        """,
    )
    return records_to_dicts(tasks)
