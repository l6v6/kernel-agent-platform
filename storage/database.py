"""SQLite persistence for shared TaskResult objects."""
import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path

from contracts import TaskResult


def _reject_nonfinite(value):
    """Reject non-finite numbers before Pydantic can serialize them as null."""
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("non-finite values cannot be stored as JSON")
    if isinstance(value, dict):
        for item in value.values():
            _reject_nonfinite(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _reject_nonfinite(item)


class SQLiteTaskRepository:
    """Persist complete snapshots. Each call uses a short-lived connection."""

    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        if self.database_path == ":memory:":
            raise ValueError("Use a file path; :memory: does not persist across connections")
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS task_results (
                    task_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    result_json TEXT NOT NULL
                )
            """)

    def _connect(self):
        return sqlite3.connect(self.database_path, timeout=10)

    def save_task_result(self, result: TaskResult) -> None:
        if not isinstance(result, TaskResult):
            raise TypeError("result must be a TaskResult")
        _reject_nonfinite(result.model_dump())
        payload = json.dumps(result.model_dump(mode="json"), allow_nan=False, ensure_ascii=False)
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                INSERT INTO task_results (task_id, status, created_at, result_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    status=excluded.status,
                    created_at=excluded.created_at,
                    result_json=excluded.result_json
            """, (result.task.task_id, result.task.status.value,
                  result.task.created_at.isoformat(), payload))

    def get_task_result(self, task_id: str) -> TaskResult | None:
        with closing(self._connect()) as connection, connection:
            row = connection.execute(
                "SELECT result_json FROM task_results WHERE task_id = ?", (task_id,)
            ).fetchone()
        return TaskResult.model_validate_json(row[0]) if row else None

    def list_task_results(self, status=None, limit=20, offset=0):
        """Return (results, total), ordered by creation time and task ID."""
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit must be an integer from 1 to 100")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be a non-negative integer")
        if status is not None:
            from contracts import TaskStatus
            status = TaskStatus(status).value
        where = " WHERE status = ?" if status is not None else ""
        params = (status,) if status is not None else ()
        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN")
            total = connection.execute("SELECT COUNT(*) FROM task_results" + where, params).fetchone()[0]
            rows = connection.execute(
                "SELECT result_json FROM task_results" + where +
                " ORDER BY created_at DESC, task_id DESC LIMIT ? OFFSET ?",
                (*params, limit, offset),
            ).fetchall()
        return [TaskResult.model_validate_json(row[0]) for row in rows], total
