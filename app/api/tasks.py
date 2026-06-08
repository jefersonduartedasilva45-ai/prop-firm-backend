"""
PropDesk OS — Endpoints de tarefas / agenda inteligente.
"""

import asyncpg
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user, require_manager_or_admin
from app.core.database import get_db
from app.models.schemas import TaskCreate, TaskOut, TaskUpdate

router = APIRouter(prefix="/api/v1/tasks", tags=["Tasks"])


@router.get("")
async def list_tasks(
    task_status: str | None = Query(None, alias="status"),
    priority: str | None = None,
    trader_id: int | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    conditions: list[str] = []
    params: list = []
    idx = 1

    if task_status:
        conditions.append(f"t.status = ${idx}")
        params.append(task_status)
        idx += 1
    if priority:
        conditions.append(f"t.priority = ${idx}")
        params.append(priority)
        idx += 1
    if trader_id:
        conditions.append(f"t.trader_id = ${idx}")
        params.append(trader_id)
        idx += 1

    where = "WHERE " + " AND ".join(conditions) if conditions else ""

    total = await db.fetchval(f"SELECT COUNT(*) FROM tasks t {where}", *params)

    rows = await db.fetch(
        f"""
        SELECT t.*, tr.name as trader_name
        FROM tasks t
        LEFT JOIN traders tr ON tr.id = t.trader_id
        {where}
        ORDER BY
            CASE t.priority
                WHEN 'critical' THEN 0
                WHEN 'high' THEN 1
                WHEN 'medium' THEN 2
                WHEN 'low' THEN 3
            END,
            t.due_date,
            t.created_at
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


@router.get("/week")
async def get_weekly_tasks(
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    rows = await db.fetch(
        """
        SELECT t.*, tr.name as trader_name, me.event_name, me.impact_level
        FROM tasks t
        LEFT JOIN traders tr ON tr.id = t.trader_id
        LEFT JOIN market_events me ON me.event_date = t.due_date
        WHERE t.due_date BETWEEN CURRENT_DATE AND CURRENT_DATE + 6
          AND t.status != 'cancelled'
        ORDER BY
            CASE WHEN me.impact_level = 'high' THEN 0 ELSE 1 END,
            CASE t.priority
                WHEN 'critical' THEN 0
                WHEN 'high' THEN 1
                WHEN 'medium' THEN 2
                WHEN 'low' THEN 3
            END,
            t.due_date, t.created_at
        """
    )
    return [dict(r) for r in rows]


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(
    task_id: int,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(get_current_user),
):
    row = await db.fetchrow("SELECT * FROM tasks WHERE id = $1", task_id)
    if not row:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
    return dict(row)


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    row = await db.fetchrow(
        """
        INSERT INTO tasks (title, description, priority, category,
                           trader_id, due_date, due_time, assigned_to, created_by)
        VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
        RETURNING *
        """,
        payload.title,
        payload.description,
        payload.priority.value,
        payload.category,
        payload.trader_id,
        payload.due_date,
        payload.due_time,
        payload.assigned_to,
        _user["username"],
    )
    return dict(row)


@router.put("/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: int,
    payload: TaskUpdate,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    existing = await db.fetchrow("SELECT id FROM tasks WHERE id = $1", task_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")

    updates = {}
    for k, v in payload.model_dump().items():
        if v is not None:
            updates[k] = v.value if hasattr(v, "value") else v

    if not updates:
        raise HTTPException(status_code=400, detail="Nenhum campo para atualizar")

    set_parts = []
    params = []
    for i, (key, val) in enumerate(updates.items(), start=1):
        set_parts.append(f"{key} = ${i}")
        params.append(val)

    if "status" in updates and updates["status"] == "done":
        set_parts.append("completed_at = NOW()")

    params.append(task_id)
    row = await db.fetchrow(
        f"UPDATE tasks SET {', '.join(set_parts)} WHERE id = ${len(params)} RETURNING *",
        *params,
    )
    return dict(row)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: int,
    db: asyncpg.Connection = Depends(get_db),
    _user: dict = Depends(require_manager_or_admin),
):
    result = await db.execute("DELETE FROM tasks WHERE id = $1", task_id)
    if result == "DELETE 0":
        raise HTTPException(status_code=404, detail="Tarefa não encontrada")
