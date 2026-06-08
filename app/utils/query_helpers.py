"""
Shared SQL fragments and query utilities.

Eliminates the duplicated priority CASE clause that appeared in:
  - get_weekly_tasks
  - get_email_queue
  - (and would appear in any future priority-sorted query)
"""

# Standard priority ordering used across task and email queries.
# Usage: f"ORDER BY {PRIORITY_ORDER_CLAUSE}, ..."
PRIORITY_ORDER_CLAUSE = """CASE priority
    WHEN 'critical' THEN 0
    WHEN 'high'     THEN 1
    WHEN 'medium'   THEN 2
    WHEN 'low'      THEN 3
  END"""


def priority_order_clause(column: str = "priority") -> str:
    """Generate a CASE clause for priority ordering on an arbitrary column.

    Args:
        column: The SQL column name (e.g. 'e.urgency', 't.priority').
    """
    return f"""CASE {column}
    WHEN 'critical' THEN 0
    WHEN 'high'     THEN 1
    WHEN 'medium'   THEN 2
    WHEN 'low'      THEN 3
  END"""
