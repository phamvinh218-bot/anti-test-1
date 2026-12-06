"""Quản lý kết nối và khởi tạo lược đồ SQLite thread-safe cho PODO-full."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Iterator

from .config import resolve_db_path

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    focus_minutes INTEGER NOT NULL DEFAULT 25 CHECK (focus_minutes BETWEEN 1 AND 180),
    short_minutes INTEGER NOT NULL DEFAULT 5 CHECK (short_minutes BETWEEN 1 AND 180),
    long_minutes INTEGER NOT NULL DEFAULT 15 CHECK (long_minutes BETWEEN 1 AND 180),
    sound_enabled INTEGER NOT NULL DEFAULT 1 CHECK (sound_enabled IN (0, 1)),
    theme TEXT NOT NULL DEFAULT 'light' CHECK (theme IN ('light', 'dark')),
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    color TEXT NOT NULL DEFAULT '#d95d39',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    estimated_pomodoros INTEGER NOT NULL DEFAULT 1 CHECK (estimated_pomodoros BETWEEN 1 AND 50),
    created_at TEXT NOT NULL,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS task_tags (
    task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (task_id, tag_id)
);

CREATE TABLE IF NOT EXISTS focus_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mode TEXT NOT NULL CHECK (mode IN ('focus', 'short', 'long')),
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes >= 1),
    duration_seconds INTEGER NOT NULL CHECK (duration_seconds >= 1),
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    session_date TEXT NOT NULL,
    task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    task_title_snapshot TEXT,
    project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
    project_name_snapshot TEXT NOT NULL DEFAULT 'Không phân loại',
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS session_tags (
    session_id INTEGER NOT NULL REFERENCES focus_sessions(id) ON DELETE CASCADE,
    tag_name TEXT NOT NULL,
    PRIMARY KEY (session_id, tag_name)
);

CREATE INDEX IF NOT EXISTS idx_sessions_date_mode ON focus_sessions(session_date, mode);
CREATE INDEX IF NOT EXISTS idx_sessions_project ON focus_sessions(project_id);
CREATE INDEX IF NOT EXISTS idx_tasks_done_created ON tasks(done, created_at);
"""


def now_iso() -> str:
    """Trả về thời gian local hiện tại dạng ISO 8601 chuẩn giây."""
    return datetime.now().isoformat(timespec="seconds")


class Database:
    """Trình quản lý cơ sở dữ liệu SQLite với khóa RLock cho tác vụ ghi đồng thời."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = resolve_db_path(db_path)
        self._lock = threading.RLock()
        self.init_schema()

    def connect(self) -> sqlite3.Connection:
        """Mở kết nối SQLite mới và thiết lập đầy đủ PRAGMA bắt buộc."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=5.0,
            isolation_level=None,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    def init_schema(self) -> None:
        """Khởi tạo các bảng, chỉ mục, chế độ WAL và dòng cài đặt mặc định duy nhất."""
        with self._lock:
            conn = self.connect()
            try:
                conn.execute("PRAGMA journal_mode = WAL;")
                conn.executescript(SCHEMA_SQL)
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute("SELECT COUNT(*) AS cnt FROM settings").fetchone()
                if row is not None and row["cnt"] == 0:
                    conn.execute(
                        """
                        INSERT INTO settings (
                            id, focus_minutes, short_minutes, long_minutes,
                            sound_enabled, theme, updated_at
                        ) VALUES (1, 25, 5, 15, 1, 'light', ?)
                        """,
                        (now_iso(),),
                    )
                if conn.in_transaction:
                    conn.execute("COMMIT;")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    @contextmanager
    def read_connection(self) -> Iterator[sqlite3.Connection]:
        """Mở kết nối chỉ đọc an toàn và tự động đóng sau khi dùng."""
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def write_transaction(self) -> Iterator[sqlite3.Connection]:
        """Mở giao dịch ghi được bảo vệ bởi RLock và BEGIN IMMEDIATE."""
        with self._lock:
            conn = self.connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                yield conn
                if conn.in_transaction:
                    conn.execute("COMMIT;")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK;")
                raise
            finally:
                conn.close()

    def is_ready(self) -> bool:
        """Kiểm tra cơ sở dữ liệu sẵn sàng truy vấn."""
        try:
            with self.read_connection() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False
