"""Durable local storage for translation task metadata."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path


class HistoryStore:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            self._create_tasks_table(connection)
            columns = {row[1]: row for row in connection.execute("PRAGMA table_info(tasks)")}
            if "progress" not in columns:
                connection.execute("ALTER TABLE tasks ADD COLUMN progress INTEGER DEFAULT 0")
            if "progress_message" not in columns:
                connection.execute(
                    "ALTER TABLE tasks ADD COLUMN progress_message TEXT NOT NULL DEFAULT '等待开始'"
                )
            if "profile_id" not in columns:
                connection.execute("ALTER TABLE tasks ADD COLUMN profile_id TEXT")
            if "profile_name" not in columns:
                connection.execute("ALTER TABLE tasks ADD COLUMN profile_name TEXT")
            if columns.get("progress") and columns["progress"][3]:
                self._rebuild_for_nullable_progress(connection)

    @staticmethod
    def _create_tasks_table(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                source_lang TEXT NOT NULL,
                target_lang TEXT NOT NULL,
                source_path TEXT NOT NULL,
                output_dir TEXT NOT NULL,
                options_json TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT,
                duration_seconds REAL,
                mono_path TEXT,
                dual_path TEXT,
                error_summary TEXT,
                progress INTEGER DEFAULT 0,
                progress_message TEXT NOT NULL DEFAULT '等待开始',
                profile_id TEXT,
                profile_name TEXT
            )
            """
        )

    def _rebuild_for_nullable_progress(self, connection: sqlite3.Connection) -> None:
        connection.execute("ALTER TABLE tasks RENAME TO tasks_before_progress_migration")
        self._create_tasks_table(connection)
        columns = ", ".join(
            (
                "id", "filename", "source_lang", "target_lang", "source_path", "output_dir",
                "options_json", "status", "created_at", "started_at", "completed_at",
                "duration_seconds", "mono_path", "dual_path", "error_summary", "progress",
                "progress_message", "profile_id", "profile_name",
            )
        )
        connection.execute(
            f"INSERT INTO tasks ({columns}) SELECT {columns} FROM tasks_before_progress_migration"
        )
        connection.execute("DROP TABLE tasks_before_progress_migration")

    def create_task(
        self,
        filename: str,
        source_lang: str,
        target_lang: str,
        source_path: str,
        output_dir: str,
        options: dict | None = None,
        profile_id: str | None = None,
        profile_name: str | None = None,
    ) -> dict:
        task = {
            "id": str(uuid.uuid4()),
            "filename": filename,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "source_path": source_path,
            "output_dir": output_dir,
            "options": options or {},
            "status": "queued",
            "created_at": self._now(),
            "profile_id": profile_id,
            "profile_name": profile_name,
        }
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO tasks (
                    id, filename, source_lang, target_lang, source_path, output_dir,
                    options_json, status, created_at, profile_id, profile_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task["id"],
                    task["filename"],
                    task["source_lang"],
                    task["target_lang"],
                    task["source_path"],
                    task["output_dir"],
                    json.dumps(task["options"]),
                    task["status"],
                    task["created_at"],
                    task["profile_id"],
                    task["profile_name"],
                ),
            )
        return self.get_task(task["id"])

    def get_task(self, task_id: str) -> dict | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._task_from_row(row) if row else None

    def list_tasks(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC, rowid DESC"
            ).fetchall()
        return [self._task_from_row(row) for row in rows]

    def mark_running(self, task_id: str) -> dict:
        return self._update(
            task_id,
            status="running",
            started_at=self._now(),
            error_summary=None,
            progress=None,
            progress_message="正在准备翻译",
        )

    def complete_task(
        self, task_id: str, mono_path: str | None, dual_path: str | None, duration_seconds: float
    ) -> dict:
        return self._update(
            task_id,
            status="completed",
            completed_at=self._now(),
            duration_seconds=duration_seconds,
            mono_path=mono_path,
            dual_path=dual_path,
            error_summary=None,
            progress=100,
            progress_message="翻译完成",
        )

    def fail_task(self, task_id: str, error_summary: str, duration_seconds: float | None = None) -> dict:
        return self._update(
            task_id,
            status="failed",
            completed_at=self._now(),
            duration_seconds=duration_seconds,
            error_summary=error_summary,
            progress_message="翻译失败",
        )

    def update_progress(self, task_id: str, progress: int | None, message: str) -> dict:
        if progress is not None and not 0 <= progress <= 100:
            raise ValueError("progress must be between 0 and 100")
        return self._update(task_id, progress=progress, progress_message=message)

    def requeue_task(self, task_id: str) -> dict:
        task = self.get_task(task_id)
        if task is None:
            raise KeyError(task_id)
        if task["status"] != "failed":
            raise ValueError("only failed tasks can be retried")
        return self._update(
            task_id,
            status="queued",
            started_at=None,
            completed_at=None,
            duration_seconds=None,
            mono_path=None,
            dual_path=None,
            error_summary=None,
            progress=0,
            progress_message="等待重试",
        )

    def delete_task(self, task_id: str) -> bool:
        with self._connect() as connection:
            deleted = connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,)).rowcount
        return deleted == 1

    def _update(self, task_id: str, **changes: object) -> dict:
        if not changes:
            task = self.get_task(task_id)
            if task is None:
                raise KeyError(task_id)
            return task

        assignments = ", ".join(f"{column} = ?" for column in changes)
        with self._connect() as connection:
            result = connection.execute(
                f"UPDATE tasks SET {assignments} WHERE id = ?",
                (*changes.values(), task_id),
            )
        if result.rowcount != 1:
            raise KeyError(task_id)
        return self.get_task(task_id)

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    @staticmethod
    def _task_from_row(row: sqlite3.Row) -> dict:
        task = dict(row)
        task["options"] = json.loads(task.pop("options_json"))
        return task
