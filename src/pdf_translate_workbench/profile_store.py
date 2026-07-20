"""Non-sensitive metadata for named SiliconFlow service profiles."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path


class ProfileStore:
    def __init__(self, database_path: Path, settings):
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings = settings
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS service_profiles (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                    provider TEXT NOT NULL,
                    api_base TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 0,
                    key_hint TEXT NOT NULL,
                    connection_status TEXT NOT NULL DEFAULT 'unchecked',
                    last_checked_at TEXT,
                    model_count INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def create(self, name: str, api_key: str, api_base: str = "https://api.siliconflow.cn/v1") -> dict:
        normalized_name = name.strip()
        normalized_key = api_key.strip()
        if not normalized_name:
            raise ValueError("配置名称不能为空")
        if not normalized_key:
            raise ValueError("API Key 不能为空")
        profile_id = str(uuid.uuid4())
        now = self._now()
        with self._connect() as connection:
            is_active = connection.execute("SELECT COUNT(*) FROM service_profiles").fetchone()[0] == 0
            try:
                connection.execute(
                    """
                    INSERT INTO service_profiles (
                        id, name, provider, api_base, is_active, key_hint, created_at, updated_at
                    ) VALUES (?, ?, 'siliconflow', ?, ?, ?, ?, ?)
                    """,
                    (profile_id, normalized_name, api_base, int(is_active), self.key_hint(normalized_key), now, now),
                )
            except sqlite3.IntegrityError as error:
                raise ValueError("配置名称已存在") from error
        self.settings.save_profile_api_key(profile_id, normalized_key)
        return self.get(profile_id)

    def list(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM service_profiles ORDER BY is_active DESC, created_at ASC"
            ).fetchall()
        return [dict(row) | {"is_active": bool(row["is_active"])} for row in rows]

    def get(self, profile_id: str) -> dict | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM service_profiles WHERE id = ?", (profile_id,)).fetchone()
        return self._public(row) if row else None

    def active(self) -> dict | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM service_profiles WHERE is_active = 1").fetchone()
        return self._public(row) if row else None

    def activate(self, profile_id: str) -> dict:
        with self._connect() as connection:
            if connection.execute("SELECT 1 FROM service_profiles WHERE id = ?", (profile_id,)).fetchone() is None:
                raise KeyError(profile_id)
            connection.execute("UPDATE service_profiles SET is_active = 0")
            connection.execute(
                "UPDATE service_profiles SET is_active = 1, updated_at = ? WHERE id = ?",
                (self._now(), profile_id),
            )
        return self.get(profile_id)

    def update(self, profile_id: str, name: str | None = None, api_key: str | None = None) -> dict:
        profile = self.get(profile_id)
        if profile is None:
            raise KeyError(profile_id)
        changes = {"updated_at": self._now()}
        if name is not None:
            if not name.strip():
                raise ValueError("配置名称不能为空")
            changes["name"] = name.strip()
        if api_key is not None:
            if not api_key.strip():
                raise ValueError("API Key 不能为空")
            self.settings.save_profile_api_key(profile_id, api_key)
            changes["key_hint"] = self.key_hint(api_key)
            changes["connection_status"] = "unchecked"
            changes["last_checked_at"] = None
            changes["model_count"] = None
        assignments = ", ".join(f"{column} = ?" for column in changes)
        try:
            with self._connect() as connection:
                connection.execute(
                    f"UPDATE service_profiles SET {assignments} WHERE id = ?",
                    (*changes.values(), profile_id),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError("配置名称已存在") from error
        return self.get(profile_id)

    def delete(self, profile_id: str) -> None:
        profile = self.get(profile_id)
        if profile is None:
            raise KeyError(profile_id)
        with self._connect() as connection:
            connection.execute("DELETE FROM service_profiles WHERE id = ?", (profile_id,))
            if profile["is_active"]:
                next_profile = connection.execute(
                    "SELECT id FROM service_profiles ORDER BY created_at ASC LIMIT 1"
                ).fetchone()
                if next_profile:
                    connection.execute(
                        "UPDATE service_profiles SET is_active = 1, updated_at = ? WHERE id = ?",
                        (self._now(), next_profile["id"]),
                    )
        self.settings.delete_profile_api_key(profile_id)

    def read_api_key(self, profile_id: str) -> str | None:
        return self.settings.read_profile_api_key(profile_id)

    def record_connection(self, profile_id: str, status: str, model_count: int | None = None) -> dict:
        if self.get(profile_id) is None:
            raise KeyError(profile_id)
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE service_profiles
                SET connection_status = ?, last_checked_at = ?, model_count = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, self._now(), model_count, self._now(), profile_id),
            )
        return self.get(profile_id)

    @staticmethod
    def key_hint(api_key: str) -> str:
        return f"sk-••••{api_key.strip()[-4:]}"

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    @staticmethod
    def _public(row: sqlite3.Row) -> dict:
        profile = dict(row)
        profile["is_active"] = bool(profile["is_active"])
        return profile
