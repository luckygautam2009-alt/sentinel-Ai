import sqlite3
from datetime import datetime, timezone
from typing import Optional

from app.models.schemas import Task, Priority, TaskStatus, RouteTarget

DB_PATH = "sentinel.db"

# Priority order for sorting: lower number = higher priority = dequeued first
PRIORITY_ORDER = {
    Priority.CRITICAL: 0,
    Priority.HIGH: 1,
    Priority.NORMAL: 2,
    Priority.LOW: 3,
}


class TaskQueue:
    """
    SQLite-backed persistent queue for tasks.
    This is what makes Sentinel AI "offline-first" — tasks survive
    app restarts, crashes, and network loss because they live on disk,
    not just in memory.
    """

    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        # check_same_thread=False because FastAPI may call us from
        # different async contexts/threads.
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row  # lets us access columns by name
        return conn

    def _init_db(self):
        """Creates the tasks table if it doesn't already exist and handles migrations."""
        conn = self._get_connection()
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                prompt TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                route TEXT NOT NULL,
                route_note TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT,
                result TEXT,
                retry_count INTEGER NOT NULL DEFAULT 0,
                error TEXT,
                image_data TEXT,
                image_media_type TEXT
            )
            """
        )
        # Migrate existing table if missing columns
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(tasks)")
        columns = [column[1] for column in cursor.fetchall()]
        if "image_data" not in columns:
            cursor.execute("ALTER TABLE tasks ADD COLUMN image_data TEXT")
        if "image_media_type" not in columns:
            cursor.execute("ALTER TABLE tasks ADD COLUMN image_media_type TEXT")
        if "route_note" not in columns:
            cursor.execute("ALTER TABLE tasks ADD COLUMN route_note TEXT")

        conn.commit()
        conn.close()

    def enqueue(self, task: Task) -> Task:
        """Inserts a new task into the queue."""
        conn = self._get_connection()
        conn.execute(
            """
            INSERT INTO tasks (id, prompt, priority, status, route, route_note, created_at,
                                completed_at, result, retry_count, error, image_data, image_media_type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                task.id,
                task.prompt,
                task.priority.value,
                task.status.value,
                task.route.value,
                task.route_note,
                task.created_at.isoformat(),
                task.completed_at.isoformat() if task.completed_at else None,
                task.result,
                task.retry_count,
                task.error,
                task.image_data,
                task.image_media_type,
            ),
        )
        conn.commit()
        conn.close()
        return task

    def dequeue_next(self) -> Optional[Task]:
        """
        Returns the highest-priority PENDING task (critical > high > normal > low,
        FIFO within the same priority) WITHOUT removing it from the table —
        we mark it 'processing' instead, so it's not lost if something crashes
        mid-way. Returns None if the queue is empty.
        """
        conn = self._get_connection()
        rows = conn.execute(
            "SELECT * FROM tasks WHERE status = ?",
            (TaskStatus.PENDING.value,),
        ).fetchall()
        conn.close()

        if not rows:
            return None

        rows_sorted = sorted(
            rows,
            key=lambda r: (PRIORITY_ORDER[Priority(r["priority"])], r["created_at"]),
        )
        next_row = rows_sorted[0]
        task = self._row_to_task(next_row)

        self.update_status(task.id, TaskStatus.PROCESSING)
        task.status = TaskStatus.PROCESSING
        return task

    def update_status(
        self,
        task_id: str,
        status: TaskStatus,
        result: Optional[str] = None,
        error: Optional[str] = None,
        route: Optional[RouteTarget] = None,
        route_note: Optional[str] = None,
    ) -> None:
        """Updates a task's status (and optionally result/error/route/route_note)."""
        conn = self._get_connection()
        completed_at = (
            datetime.now(timezone.utc).isoformat()
            if status in (TaskStatus.COMPLETED, TaskStatus.FAILED)
            else None
        )

        fields = ["status = ?"]
        values = [status.value]

        if result is not None:
            fields.append("result = ?")
            values.append(result)
        if error is not None:
            fields.append("error = ?")
            values.append(error)
        elif status == TaskStatus.COMPLETED:
            # Explicitly clear stale errors when task succeeds
            fields.append("error = ?")
            values.append(None)
        if route is not None:
            fields.append("route = ?")
            values.append(route.value)
        if route_note is not None:
            fields.append("route_note = ?")
            values.append(route_note)
        if completed_at is not None:
            fields.append("completed_at = ?")
            values.append(completed_at)

        values.append(task_id)
        conn.execute(f"UPDATE tasks SET {', '.join(fields)} WHERE id = ?", values)
        conn.commit()
        conn.close()

    def increment_retry(self, task_id: str) -> None:
        conn = self._get_connection()
        conn.execute(
            "UPDATE tasks SET retry_count = retry_count + 1 WHERE id = ?",
            (task_id,),
        )
        conn.commit()
        conn.close()

    def list_tasks(self, status: Optional[TaskStatus] = None) -> list[Task]:
        """Lists all tasks, optionally filtered by status."""
        conn = self._get_connection()
        if status is not None:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE status = ? ORDER BY created_at",
                (status.value,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM tasks ORDER BY created_at").fetchall()
        conn.close()
        return [self._row_to_task(r) for r in rows]

    def get_task(self, task_id: str) -> Optional[Task]:
        conn = self._get_connection()
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        conn.close()
        return self._row_to_task(row) if row else None

    def queue_depth(self) -> int:
        """How many tasks are still PENDING or QUEUED_OFFLINE (not yet resolved)."""
        conn = self._get_connection()
        row = conn.execute(
            "SELECT COUNT(*) as c FROM tasks WHERE status IN (?, ?)",
            (TaskStatus.PENDING.value, TaskStatus.QUEUED_OFFLINE.value),
        ).fetchone()
        conn.close()
        return row["c"]

    def clear_tasks(self) -> int:
        """Clears all tasks from the SQLite database and returns the count of deleted tasks."""
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM tasks")
        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        return deleted_count


    def _row_to_task(self, row: sqlite3.Row) -> Task:
        """Converts a raw SQLite row back into a Task (Pydantic model)."""
        keys = row.keys()
        return Task(
            id=row["id"],
            prompt=row["prompt"],
            priority=Priority(row["priority"]),
            status=TaskStatus(row["status"]),
            route=RouteTarget(row["route"]),
            route_note=row["route_note"] if "route_note" in keys else None,
            created_at=row["created_at"],
            completed_at=row["completed_at"],
            result=row["result"],
            retry_count=row["retry_count"],
            error=row["error"],
            image_data=row["image_data"] if "image_data" in keys else None,
            image_media_type=row["image_media_type"] if "image_media_type" in keys else None,
        )


# Single shared instance — import THIS everywhere
task_queue = TaskQueue()