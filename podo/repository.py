"""Tầng truy cập dữ liệu và kiểm tra nghiệp vụ cho PODO-full."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

from .config import (
    DEFAULT_PROJECT_COLOR,
    HEX_COLOR_RE,
    ISO_DATE_RE,
    MAX_DURATION_MINUTES,
    MAX_DURATION_SECONDS,
    MAX_ESTIMATED_POMODOROS,
    MAX_NOTES_LENGTH,
    MAX_PROJECT_NAME_LENGTH,
    MAX_TAG_NAME_LENGTH,
    MAX_TASK_TITLE_LENGTH,
    MIN_DURATION_MINUTES,
    MIN_DURATION_SECONDS,
    MIN_ESTIMATED_POMODOROS,
    MODE_ALIASES,
    UNCATEGORIZED_PROJECT_NAME,
    VALID_THEMES,
)
from .db import Database, now_iso


class ApiError(Exception):
    """Lỗi nghiệp vụ/kiểm tra đầu vào có mã HTTP và thông báo tiếng Việt."""

    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def require_int(
    value: Any,
    field_name: str,
    *,
    min_val: int | None = None,
    max_val: int | None = None,
) -> int:
    """Kiểm tra chặt kiểu int (từ chối bool, float, str) và khoảng giá trị."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(400, "validation_error", f"Trường '{field_name}' phải là số nguyên.")
    if min_val is not None and value < min_val:
        raise ApiError(
            400,
            "validation_error",
            f"Trường '{field_name}' phải lớn hơn hoặc bằng {min_val}.",
        )
    if max_val is not None and value > max_val:
        raise ApiError(
            400,
            "validation_error",
            f"Trường '{field_name}' phải nhỏ hơn hoặc bằng {max_val}.",
        )
    return value


def require_bool(value: Any, field_name: str) -> bool:
    """Kiểm tra chặt kiểu bool."""
    if not isinstance(value, bool):
        raise ApiError(400, "validation_error", f"Trường '{field_name}' phải là giá trị đúng/sai (boolean).")
    return value


def require_str(
    value: Any,
    field_name: str,
    *,
    min_len: int = 1,
    max_len: int | None = None,
) -> str:
    """Kiểm tra chuỗi ký tự sau khi loại bỏ khoảng trắng đầu/cuối."""
    if not isinstance(value, str):
        raise ApiError(400, "validation_error", f"Trường '{field_name}' phải là chuỗi văn bản.")
    cleaned = value.strip()
    if len(cleaned) < min_len:
        raise ApiError(400, "validation_error", f"Trường '{field_name}' không được để trống.")
    if max_len is not None and len(cleaned) > max_len:
        raise ApiError(
            400,
            "validation_error",
            f"Trường '{field_name}' không được vượt quá {max_len} ký tự.",
        )
    return cleaned


def parse_iso_date(value: Any, field_name: str) -> date:
    """Kiểm tra ngày nghiêm ngặt theo định dạng YYYY-MM-DD."""
    if not isinstance(value, str):
        raise ApiError(400, "validation_error", f"Tham số '{field_name}' phải là chuỗi ngày YYYY-MM-DD.")
    text = value.strip()
    if not ISO_DATE_RE.match(text):
        raise ApiError(400, "validation_error", f"Tham số '{field_name}' không đúng định dạng YYYY-MM-DD.")
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ApiError(400, "validation_error", f"Ngày '{text}' trong '{field_name}' không tồn tại trên lịch.") from exc


def parse_iso_datetime(value: Any, field_name: str) -> datetime:
    """Kiểm tra dấu thời gian ISO 8601 hợp lệ."""
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, "validation_error", f"Trường '{field_name}' phải là chuỗi thời gian ISO 8601 hợp lệ.")
    text = value.strip()
    try:
        return datetime.fromisoformat(text)
    except ValueError as exc:
        raise ApiError(
            400,
            "validation_error",
            f"Giá trị thời gian '{text}' ở trường '{field_name}' không hợp lệ.",
        ) from exc


def normalize_mode(value: Any, *, default: str | None = "focus") -> str:
    """Chuẩn hóa chế độ đồng hồ ('focus', 'short', 'long' và alias)."""
    if value is None:
        if default is not None:
            return default
        raise ApiError(400, "validation_error", "Thiếu giá trị 'mode'.")
    if not isinstance(value, str):
        raise ApiError(400, "validation_error", "Trường 'mode' phải là chuỗi ('focus', 'short', 'long').")
    key = value.strip().lower()
    if key not in MODE_ALIASES:
        raise ApiError(
            400,
            "validation_error",
            "Chế độ 'mode' không hợp lệ. Chỉ chấp nhận 'focus', 'short' hoặc 'long'.",
        )
    return MODE_ALIASES[key]


def parse_query_int(raw: str, field_name: str, *, min_val: int | None = None, max_val: int | None = None) -> int:
    """Chuyển đổi và kiểm tra tham số query kiểu số nguyên."""
    try:
        val = int(raw)
    except ValueError as exc:
        raise ApiError(400, "validation_error", f"Tham số '{field_name}' phải là số nguyên.") from exc
    if min_val is not None and val < min_val:
        raise ApiError(400, "validation_error", f"Tham số '{field_name}' phải >= {min_val}.")
    if max_val is not None and val > max_val:
        raise ApiError(400, "validation_error", f"Tham số '{field_name}' phải <= {max_val}.")
    return val


class Repository:
    """Kho dữ liệu CRUD cho cài đặt, dự án, thẻ tag, công việc và phiên tập trung."""

    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------

    @staticmethod
    def _serialize_settings(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "focus_minutes": row["focus_minutes"],
            "short_minutes": row["short_minutes"],
            "long_minutes": row["long_minutes"],
            "sound_enabled": bool(row["sound_enabled"]),
            "theme": row["theme"],
            "updated_at": row["updated_at"],
        }

    def get_settings(self) -> dict[str, Any]:
        with self.db.read_connection() as conn:
            row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
            if row is None:
                raise ApiError(500, "internal_error", "Không tìm thấy bản ghi cài đặt mặc định.")
            return self._serialize_settings(row)

    def update_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self.db.write_transaction() as conn:
            current = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
            if current is None:
                raise ApiError(500, "internal_error", "Không tìm thấy bản ghi cài đặt mặc định.")

            focus_minutes = current["focus_minutes"]
            short_minutes = current["short_minutes"]
            long_minutes = current["long_minutes"]
            sound_enabled = bool(current["sound_enabled"])
            theme = current["theme"]

            if "focus_minutes" in payload:
                focus_minutes = require_int(
                    payload["focus_minutes"],
                    "focus_minutes",
                    min_val=MIN_DURATION_MINUTES,
                    max_val=MAX_DURATION_MINUTES,
                )
            if "short_minutes" in payload:
                short_minutes = require_int(
                    payload["short_minutes"],
                    "short_minutes",
                    min_val=MIN_DURATION_MINUTES,
                    max_val=MAX_DURATION_MINUTES,
                )
            if "long_minutes" in payload:
                long_minutes = require_int(
                    payload["long_minutes"],
                    "long_minutes",
                    min_val=MIN_DURATION_MINUTES,
                    max_val=MAX_DURATION_MINUTES,
                )
            if "sound_enabled" in payload:
                sound_enabled = require_bool(payload["sound_enabled"], "sound_enabled")
            if "theme" in payload:
                raw_theme = payload["theme"]
                if not isinstance(raw_theme, str) or raw_theme.strip() not in VALID_THEMES:
                    raise ApiError(
                        400,
                        "validation_error",
                        "Giao diện 'theme' chỉ chấp nhận 'light' hoặc 'dark'.",
                    )
                theme = raw_theme.strip()

            updated_at = now_iso()
            conn.execute(
                """
                UPDATE settings
                SET focus_minutes = ?, short_minutes = ?, long_minutes = ?,
                    sound_enabled = ?, theme = ?, updated_at = ?
                WHERE id = 1
                """,
                (focus_minutes, short_minutes, long_minutes, int(sound_enabled), theme, updated_at),
            )
            row = conn.execute("SELECT * FROM settings WHERE id = 1").fetchone()
            assert row is not None
            return self._serialize_settings(row)

    # ------------------------------------------------------------------
    # Projects
    # ------------------------------------------------------------------

    def list_projects(self) -> list[dict[str, Any]]:
        with self.db.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    p.id,
                    p.name,
                    p.color,
                    p.created_at,
                    (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id) AS task_count,
                    (SELECT COUNT(*) FROM focus_sessions s WHERE s.project_id = p.id AND s.mode = 'focus') AS session_count
                FROM projects p
                ORDER BY p.name COLLATE NOCASE ASC, p.id ASC
                """
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "color": r["color"],
                    "task_count": r["task_count"],
                    "session_count": r["session_count"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def create_project(self, payload: dict[str, Any]) -> dict[str, Any]:
        name = require_str(payload.get("name"), "name", min_len=1, max_len=MAX_PROJECT_NAME_LENGTH)
        raw_color = payload.get("color")
        if raw_color is None:
            color = DEFAULT_PROJECT_COLOR
        else:
            if not isinstance(raw_color, str) or not HEX_COLOR_RE.match(raw_color.strip()):
                raise ApiError(
                    400,
                    "validation_error",
                    "Màu dự án 'color' phải đúng định dạng hex #RRGGBB (ví dụ: #d95d39).",
                )
            color = raw_color.strip().lower()

        with self.db.write_transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM projects WHERE name = ? COLLATE NOCASE",
                (name,),
            ).fetchone()
            if existing is not None:
                raise ApiError(409, "conflict", f"Dự án '{name}' đã tồn tại.")

            created_at = now_iso()
            cur = conn.execute(
                "INSERT INTO projects (name, color, created_at) VALUES (?, ?, ?)",
                (name, color, created_at),
            )
            project_id = cur.lastrowid
            return {
                "id": project_id,
                "name": name,
                "color": color,
                "task_count": 0,
                "session_count": 0,
                "created_at": created_at,
            }

    def delete_project(self, project_id: int) -> dict[str, Any]:
        with self.db.write_transaction() as conn:
            cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            if cur.rowcount == 0:
                raise ApiError(404, "not_found", f"Không tìm thấy dự án có mã {project_id}.")
            return {"deleted": True, "id": project_id}

    def _get_or_create_project(self, conn: sqlite3.Connection, project_name: str) -> sqlite3.Row:
        clean_name = require_str(
            project_name,
            "project_name",
            min_len=1,
            max_len=MAX_PROJECT_NAME_LENGTH,
        )
        row = conn.execute(
            "SELECT id, name, color, created_at FROM projects WHERE name = ? COLLATE NOCASE",
            (clean_name,),
        ).fetchone()
        if row is not None:
            return row
        created_at = now_iso()
        cur = conn.execute(
            "INSERT INTO projects (name, color, created_at) VALUES (?, ?, ?)",
            (clean_name, DEFAULT_PROJECT_COLOR, created_at),
        )
        new_row = conn.execute(
            "SELECT id, name, color, created_at FROM projects WHERE id = ?",
            (cur.lastrowid,),
        ).fetchone()
        assert new_row is not None
        return new_row

    # ------------------------------------------------------------------
    # Tags
    # ------------------------------------------------------------------

    def list_tags(self) -> list[dict[str, Any]]:
        with self.db.read_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    tg.id,
                    tg.name,
                    tg.created_at,
                    (SELECT COUNT(*) FROM task_tags tt WHERE tt.tag_id = tg.id) AS task_count
                FROM tags tg
                ORDER BY tg.name COLLATE NOCASE ASC, tg.id ASC
                """
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "name": r["name"],
                    "task_count": r["task_count"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def create_tag(self, payload: dict[str, Any]) -> dict[str, Any]:
        name = require_str(payload.get("name"), "name", min_len=1, max_len=MAX_TAG_NAME_LENGTH)
        with self.db.write_transaction() as conn:
            existing = conn.execute(
                "SELECT id FROM tags WHERE name = ? COLLATE NOCASE",
                (name,),
            ).fetchone()
            if existing is not None:
                raise ApiError(409, "conflict", f"Thẻ '{name}' đã tồn tại.")
            created_at = now_iso()
            cur = conn.execute(
                "INSERT INTO tags (name, created_at) VALUES (?, ?)",
                (name, created_at),
            )
            return {
                "id": cur.lastrowid,
                "name": name,
                "task_count": 0,
                "created_at": created_at,
            }

    def delete_tag(self, tag_id: int) -> dict[str, Any]:
        with self.db.write_transaction() as conn:
            cur = conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
            if cur.rowcount == 0:
                raise ApiError(404, "not_found", f"Không tìm thấy thẻ có mã {tag_id}.")
            return {"deleted": True, "id": tag_id}

    def _upsert_canonical_tags(self, conn: sqlite3.Connection, raw_tags: Any) -> list[tuple[int, str]]:
        """Chuẩn hóa danh sách thẻ tag, ưu tiên giữ nguyên tên chuẩn đã có (COLLATE NOCASE)."""
        if not isinstance(raw_tags, list):
            raise ApiError(400, "validation_error", "Trường 'tags' phải là một danh sách chuỗi.")

        seen_lower: set[str] = set()
        resolved: list[tuple[int, str]] = []
        for item in raw_tags:
            if not isinstance(item, str):
                raise ApiError(400, "validation_error", "Mỗi thẻ trong 'tags' phải là chuỗi ký tự.")
            clean = item.strip()
            if not clean:
                continue
            if len(clean) > MAX_TAG_NAME_LENGTH:
                raise ApiError(
                    400,
                    "validation_error",
                    f"Tên thẻ '{clean}' vượt quá {MAX_TAG_NAME_LENGTH} ký tự.",
                )
            lowered = clean.lower()
            if lowered in seen_lower:
                continue
            seen_lower.add(lowered)

            row = conn.execute(
                "SELECT id, name FROM tags WHERE name = ? COLLATE NOCASE",
                (clean,),
            ).fetchone()
            if row is not None:
                resolved.append((row["id"], row["name"]))
            else:
                cur = conn.execute(
                    "INSERT INTO tags (name, created_at) VALUES (?, ?)",
                    (clean, now_iso()),
                )
                assert cur.lastrowid is not None
                resolved.append((cur.lastrowid, clean))
        return resolved

    # ------------------------------------------------------------------
    # Tasks
    # ------------------------------------------------------------------

    def _fetch_task_tags_map(self, conn: sqlite3.Connection, task_ids: list[int]) -> dict[int, list[str]]:
        if not task_ids:
            return {}
        placeholders = ",".join("?" for _ in task_ids)
        rows = conn.execute(
            f"""
            SELECT tt.task_id, tg.name
            FROM task_tags tt
            JOIN tags tg ON tg.id = tt.tag_id
            WHERE tt.task_id IN ({placeholders})
            ORDER BY tg.name COLLATE NOCASE ASC, tg.id ASC
            """,
            task_ids,
        ).fetchall()
        mapping: dict[int, list[str]] = {tid: [] for tid in task_ids}
        for r in rows:
            mapping[r["task_id"]].append(r["name"])
        return mapping

    def _fetch_task_by_id(self, conn: sqlite3.Connection, task_id: int) -> dict[str, Any] | None:
        row = conn.execute(
            """
            SELECT
                t.*,
                p.name AS project_name,
                p.color AS project_color,
                (
                    SELECT COUNT(*)
                    FROM focus_sessions fs
                    WHERE fs.task_id = t.id AND fs.mode = 'focus'
                ) AS completed_pomodoros
            FROM tasks t
            LEFT JOIN projects p ON p.id = t.project_id
            WHERE t.id = ?
            """,
            (task_id,),
        ).fetchone()
        if row is None:
            return None
        tags_map = self._fetch_task_tags_map(conn, [task_id])
        return self._serialize_task(row, tags_map.get(task_id, []))

    @staticmethod
    def _serialize_task(row: sqlite3.Row, tags: list[str]) -> dict[str, Any]:
        project = None
        if row["project_id"] is not None:
            project = {
                "id": row["project_id"],
                "name": row["project_name"],
                "color": row["project_color"],
            }
        return {
            "id": row["id"],
            "title": row["title"],
            "done": bool(row["done"]),
            "estimated_pomodoros": row["estimated_pomodoros"],
            "completed_pomodoros": row["completed_pomodoros"],
            "project": project,
            "tags": tags,
            "created_at": row["created_at"],
            "completed_at": row["completed_at"],
        }

    def list_tasks(
        self,
        *,
        done: str = "all",
        project_id: int | None = None,
        tag: str | None = None,
    ) -> list[dict[str, Any]]:
        done_clean = done.strip().lower()
        if done_clean not in ("all", "true", "false"):
            raise ApiError(
                400,
                "validation_error",
                "Tham số 'done' chỉ chấp nhận 'all', 'true' hoặc 'false'.",
            )

        conditions: list[str] = []
        params: list[Any] = []

        if done_clean == "true":
            conditions.append("t.done = 1")
        elif done_clean == "false":
            conditions.append("t.done = 0")

        if project_id is not None:
            conditions.append("t.project_id = ?")
            params.append(project_id)

        if tag is not None and tag.strip():
            conditions.append(
                """
                EXISTS (
                    SELECT 1
                    FROM task_tags tt
                    JOIN tags tg ON tg.id = tt.tag_id
                    WHERE tt.task_id = t.id AND tg.name = ? COLLATE NOCASE
                )
                """
            )
            params.append(tag.strip())

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        with self.db.read_connection() as conn:
            rows = conn.execute(
                f"""
                SELECT
                    t.*,
                    p.name AS project_name,
                    p.color AS project_color,
                    (
                        SELECT COUNT(*)
                        FROM focus_sessions fs
                        WHERE fs.task_id = t.id AND fs.mode = 'focus'
                    ) AS completed_pomodoros
                FROM tasks t
                LEFT JOIN projects p ON p.id = t.project_id
                {where_sql}
                ORDER BY t.done ASC, t.created_at DESC, t.id DESC
                """,
                params,
            ).fetchall()

            task_ids = [r["id"] for r in rows]
            tags_map = self._fetch_task_tags_map(conn, task_ids)
            return [self._serialize_task(r, tags_map.get(r["id"], [])) for r in rows]

    def create_task(self, payload: dict[str, Any]) -> dict[str, Any]:
        title = require_str(payload.get("title"), "title", min_len=1, max_len=MAX_TASK_TITLE_LENGTH)

        estimated_pomodoros = 1
        if "estimated_pomodoros" in payload and payload["estimated_pomodoros"] is not None:
            estimated_pomodoros = require_int(
                payload["estimated_pomodoros"],
                "estimated_pomodoros",
                min_val=MIN_ESTIMATED_POMODOROS,
                max_val=MAX_ESTIMATED_POMODOROS,
            )

        done = False
        if "done" in payload and payload["done"] is not None:
            done = require_bool(payload["done"], "done")

        raw_project_id = payload.get("project_id")
        raw_project_name = payload.get("project_name")
        if raw_project_name is not None and not isinstance(raw_project_name, str):
            raise ApiError(400, "validation_error", "Trường 'project_name' phải là chuỗi ký tự.")

        raw_tags = payload.get("tags")
        if raw_tags is None:
            raw_tags = []

        with self.db.write_transaction() as conn:
            project_id: int | None = None
            if raw_project_id is not None:
                project_id = require_int(raw_project_id, "project_id", min_val=1)
                proj = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
                if proj is None:
                    raise ApiError(404, "not_found", f"Không tìm thấy dự án có mã {project_id}.")
            elif isinstance(raw_project_name, str) and raw_project_name.strip():
                proj = self._get_or_create_project(conn, raw_project_name)
                project_id = proj["id"]

            canonical_tags = self._upsert_canonical_tags(conn, raw_tags)

            created_at = now_iso()
            completed_at = created_at if done else None
            cur = conn.execute(
                """
                INSERT INTO tasks (title, project_id, done, estimated_pomodoros, created_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (title, project_id, int(done), estimated_pomodoros, created_at, completed_at),
            )
            task_id = cur.lastrowid
            assert task_id is not None

            for tag_id, _ in canonical_tags:
                conn.execute(
                    "INSERT OR IGNORE INTO task_tags (task_id, tag_id) VALUES (?, ?)",
                    (task_id, tag_id),
                )

            task = self._fetch_task_by_id(conn, task_id)
            assert task is not None
            return task

    def update_task(self, task_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        with self.db.write_transaction() as conn:
            existing = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if existing is None:
                raise ApiError(404, "not_found", f"Không tìm thấy công việc có mã {task_id}.")

            title = existing["title"]
            if "title" in payload:
                title = require_str(
                    payload["title"],
                    "title",
                    min_len=1,
                    max_len=MAX_TASK_TITLE_LENGTH,
                )

            estimated_pomodoros = existing["estimated_pomodoros"]
            if "estimated_pomodoros" in payload:
                estimated_pomodoros = require_int(
                    payload["estimated_pomodoros"],
                    "estimated_pomodoros",
                    min_val=MIN_ESTIMATED_POMODOROS,
                    max_val=MAX_ESTIMATED_POMODOROS,
                )

            done = bool(existing["done"])
            completed_at = existing["completed_at"]
            if "done" in payload:
                new_done = require_bool(payload["done"], "done")
                if new_done and not done:
                    completed_at = now_iso()
                elif not new_done:
                    completed_at = None
                elif new_done and completed_at is None:
                    completed_at = now_iso()
                done = new_done

            project_id = existing["project_id"]
            has_project_id = "project_id" in payload
            has_project_name = "project_name" in payload

            if has_project_name and payload["project_name"] is not None and not isinstance(payload["project_name"], str):
                raise ApiError(400, "validation_error", "Trường 'project_name' phải là chuỗi ký tự.")

            if has_project_id:
                raw_pid = payload["project_id"]
                if raw_pid is not None:
                    pid = require_int(raw_pid, "project_id", min_val=1)
                    proj = conn.execute("SELECT id FROM projects WHERE id = ?", (pid,)).fetchone()
                    if proj is None:
                        raise ApiError(404, "not_found", f"Không tìm thấy dự án có mã {pid}.")
                    project_id = pid
                else:
                    # project_id được gửi là null -> kiểm tra project_name nếu có, ngược lại bỏ gắn dự án
                    if has_project_name and isinstance(payload["project_name"], str) and payload["project_name"].strip():
                        proj = self._get_or_create_project(conn, payload["project_name"])
                        project_id = proj["id"]
                    else:
                        project_id = None
            elif has_project_name:
                raw_pname = payload["project_name"]
                if isinstance(raw_pname, str) and raw_pname.strip():
                    proj = self._get_or_create_project(conn, raw_pname)
                    project_id = proj["id"]
                else:
                    project_id = None

            conn.execute(
                """
                UPDATE tasks
                SET title = ?, project_id = ?, done = ?, estimated_pomodoros = ?, completed_at = ?
                WHERE id = ?
                """,
                (title, project_id, int(done), estimated_pomodoros, completed_at, task_id),
            )

            if "tags" in payload:
                raw_tags = [] if payload["tags"] is None else payload["tags"]
                canonical_tags = self._upsert_canonical_tags(conn, raw_tags)
                conn.execute("DELETE FROM task_tags WHERE task_id = ?", (task_id,))
                for tag_id, _ in canonical_tags:
                    conn.execute(
                        "INSERT OR IGNORE INTO task_tags (task_id, tag_id) VALUES (?, ?)",
                        (task_id, tag_id),
                    )

            updated = self._fetch_task_by_id(conn, task_id)
            assert updated is not None
            return updated

    def delete_task(self, task_id: int) -> dict[str, Any]:
        with self.db.write_transaction() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            if cur.rowcount == 0:
                raise ApiError(404, "not_found", f"Không tìm thấy công việc có mã {task_id}.")
            return {"deleted": True, "id": task_id}

    def delete_completed_tasks(self) -> dict[str, Any]:
        with self.db.write_transaction() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE done = 1")
            return {"deleted_count": cur.rowcount}

    # ------------------------------------------------------------------
    # Focus Sessions
    # ------------------------------------------------------------------

    @staticmethod
    def fetch_session_tags_map(conn: sqlite3.Connection, session_ids: list[int]) -> dict[int, list[str]]:
        if not session_ids:
            return {}
        placeholders = ",".join("?" for _ in session_ids)
        rows = conn.execute(
            f"""
            SELECT session_id, tag_name
            FROM session_tags
            WHERE session_id IN ({placeholders})
            ORDER BY tag_name COLLATE NOCASE ASC
            """,
            session_ids,
        ).fetchall()
        mapping: dict[int, list[str]] = {sid: [] for sid in session_ids}
        for r in rows:
            mapping[r["session_id"]].append(r["tag_name"])
        return mapping

    @staticmethod
    def serialize_session(row: sqlite3.Row, tags: list[str]) -> dict[str, Any]:
        return {
            "id": row["id"],
            "mode": row["mode"],
            "duration_minutes": row["duration_minutes"],
            "duration_seconds": row["duration_seconds"],
            "started_at": row["started_at"],
            "completed_at": row["completed_at"],
            "session_date": row["session_date"],
            "task_id": row["task_id"],
            "task_title": row["task_title_snapshot"],
            "project_id": row["project_id"],
            "project_name": row["project_name_snapshot"],
            "tags": tags,
            "notes": row["notes"],
        }

    def list_sessions(
        self,
        *,
        session_date: str | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
        mode: str | None = None,
        project_id: int | None = None,
        tag: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        conditions: list[str] = []
        params: list[Any] = []

        if session_date is not None:
            parsed = parse_iso_date(session_date, "date")
            conditions.append("fs.session_date = ?")
            params.append(parsed.isoformat())

        if start_date is not None:
            parsed = parse_iso_date(start_date, "start_date")
            conditions.append("fs.session_date >= ?")
            params.append(parsed.isoformat())

        if end_date is not None:
            parsed = parse_iso_date(end_date, "end_date")
            conditions.append("fs.session_date <= ?")
            params.append(parsed.isoformat())

        if mode is not None:
            normalized_mode = normalize_mode(mode, default=None)
            conditions.append("fs.mode = ?")
            params.append(normalized_mode)

        if project_id is not None:
            conditions.append("fs.project_id = ?")
            params.append(project_id)

        if tag is not None and tag.strip():
            conditions.append(
                """
                EXISTS (
                    SELECT 1 FROM session_tags st
                    WHERE st.session_id = fs.id AND st.tag_name = ? COLLATE NOCASE
                )
                """
            )
            params.append(tag.strip())

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        today_str = date.today().isoformat()

        with self.db.read_connection() as conn:
            rows = conn.execute(
                f"""
                SELECT fs.*
                FROM focus_sessions fs
                {where_sql}
                ORDER BY fs.completed_at DESC, fs.id DESC
                LIMIT ?
                """,
                [*params, limit],
            ).fetchall()

            session_ids = [r["id"] for r in rows]
            tags_map = self.fetch_session_tags_map(conn, session_ids)
            sessions = [self.serialize_session(r, tags_map.get(r["id"], [])) for r in rows]

            summary_row = conn.execute(
                """
                SELECT
                    COUNT(*) AS focus_sessions,
                    COALESCE(SUM(duration_minutes), 0) AS focus_minutes
                FROM focus_sessions
                WHERE session_date = ? AND mode = 'focus'
                """,
                (today_str,),
            ).fetchone()

            today_summary = {
                "date": today_str,
                "focus_sessions": summary_row["focus_sessions"] if summary_row else 0,
                "focus_minutes": summary_row["focus_minutes"] if summary_row else 0,
            }

        return {
            "sessions": sessions,
            "today_summary": today_summary,
        }

    def create_session(self, payload: dict[str, Any]) -> dict[str, Any]:
        mode = normalize_mode(payload.get("mode"), default="focus")

        raw_minutes = payload.get("duration_minutes")
        raw_seconds = payload.get("duration_seconds")

        if raw_minutes is not None:
            duration_minutes = require_int(
                raw_minutes,
                "duration_minutes",
                min_val=MIN_DURATION_MINUTES,
                max_val=MAX_DURATION_MINUTES,
            )
            if raw_seconds is None:
                duration_seconds = duration_minutes * 60
            else:
                duration_seconds = require_int(
                    raw_seconds,
                    "duration_seconds",
                    min_val=MIN_DURATION_SECONDS,
                    max_val=MAX_DURATION_SECONDS,
                )
        elif raw_seconds is not None:
            duration_seconds = require_int(
                raw_seconds,
                "duration_seconds",
                min_val=MIN_DURATION_SECONDS,
                max_val=MAX_DURATION_SECONDS,
            )
            duration_minutes = max(1, round(duration_seconds / 60))
            if duration_minutes > MAX_DURATION_MINUTES:
                raise ApiError(
                    400,
                    "validation_error",
                    f"Thời lượng phiên tối đa là {MAX_DURATION_MINUTES} phút.",
                )
        else:
            raise ApiError(
                400,
                "validation_error",
                "Cần cung cấp 'duration_minutes' hoặc 'duration_seconds' để lưu phiên.",
            )

        raw_completed = payload.get("completed_at")
        if raw_completed is None:
            completed_dt = datetime.now().replace(microsecond=0)
        else:
            completed_dt = parse_iso_datetime(raw_completed, "completed_at")
        completed_at = completed_dt.isoformat(timespec="seconds")

        raw_started = payload.get("started_at")
        if raw_started is None:
            started_dt = completed_dt - timedelta(seconds=duration_seconds)
        else:
            started_dt = parse_iso_datetime(raw_started, "started_at")
        started_at = started_dt.isoformat(timespec="seconds")

        raw_session_date = payload.get("session_date")
        if raw_session_date is None:
            session_date = completed_dt.date().isoformat()
        else:
            session_date = parse_iso_date(raw_session_date, "session_date").isoformat()

        raw_notes = payload.get("notes")
        if raw_notes is None:
            notes = ""
        elif not isinstance(raw_notes, str):
            raise ApiError(400, "validation_error", "Trường 'notes' phải là chuỗi văn bản.")
        else:
            notes = raw_notes.strip()
            if len(notes) > MAX_NOTES_LENGTH:
                raise ApiError(
                    400,
                    "validation_error",
                    f"Ghi chú 'notes' không được vượt quá {MAX_NOTES_LENGTH} ký tự.",
                )

        raw_task_id = payload.get("task_id")
        raw_project_id = payload.get("project_id")
        raw_project_name = payload.get("project_name")
        if raw_project_name is not None and not isinstance(raw_project_name, str):
            raise ApiError(400, "validation_error", "Trường 'project_name' phải là chuỗi ký tự.")

        has_explicit_tags = "tags" in payload and payload["tags"] is not None

        with self.db.write_transaction() as conn:
            task_row: sqlite3.Row | None = None
            task_id: int | None = None
            task_title_snapshot: str | None = None

            if raw_task_id is not None:
                task_id = require_int(raw_task_id, "task_id", min_val=1)
                task_row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
                if task_row is None:
                    raise ApiError(404, "not_found", f"Không tìm thấy công việc có mã {task_id}.")
                task_title_snapshot = task_row["title"]

            project_id: int | None = None
            project_name_snapshot = UNCATEGORIZED_PROJECT_NAME

            if raw_project_id is not None:
                pid = require_int(raw_project_id, "project_id", min_val=1)
                proj = conn.execute("SELECT id, name FROM projects WHERE id = ?", (pid,)).fetchone()
                if proj is None:
                    raise ApiError(404, "not_found", f"Không tìm thấy dự án có mã {pid}.")
                project_id = proj["id"]
                project_name_snapshot = proj["name"]
            elif isinstance(raw_project_name, str) and raw_project_name.strip():
                proj = self._get_or_create_project(conn, raw_project_name)
                project_id = proj["id"]
                project_name_snapshot = proj["name"]
            elif task_row is not None and task_row["project_id"] is not None:
                proj = conn.execute(
                    "SELECT id, name FROM projects WHERE id = ?",
                    (task_row["project_id"],),
                ).fetchone()
                if proj is not None:
                    project_id = proj["id"]
                    project_name_snapshot = proj["name"]

            if has_explicit_tags:
                canonical_tags = self._upsert_canonical_tags(conn, payload["tags"])
                tag_names = [name for _, name in canonical_tags]
            elif task_id is not None:
                task_tags_map = self._fetch_task_tags_map(conn, [task_id])
                tag_names = task_tags_map.get(task_id, [])
            else:
                tag_names = []

            cur = conn.execute(
                """
                INSERT INTO focus_sessions (
                    mode, duration_minutes, duration_seconds,
                    started_at, completed_at, session_date,
                    task_id, task_title_snapshot,
                    project_id, project_name_snapshot, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mode,
                    duration_minutes,
                    duration_seconds,
                    started_at,
                    completed_at,
                    session_date,
                    task_id,
                    task_title_snapshot,
                    project_id,
                    project_name_snapshot,
                    notes,
                ),
            )
            session_id = cur.lastrowid
            assert session_id is not None

            for tname in tag_names:
                conn.execute(
                    "INSERT OR IGNORE INTO session_tags (session_id, tag_name) VALUES (?, ?)",
                    (session_id, tname),
                )

            created_row = conn.execute(
                "SELECT * FROM focus_sessions WHERE id = ?",
                (session_id,),
            ).fetchone()
            assert created_row is not None
            saved_tags = self.fetch_session_tags_map(conn, [session_id]).get(session_id, [])
            return self.serialize_session(created_row, saved_tags)

    def delete_session(self, session_id: int) -> dict[str, Any]:
        with self.db.write_transaction() as conn:
            cur = conn.execute("DELETE FROM focus_sessions WHERE id = ?", (session_id,))
            if cur.rowcount == 0:
                raise ApiError(404, "not_found", f"Không tìm thấy phiên tập trung có mã {session_id}.")
            return {"deleted": True, "id": session_id}
