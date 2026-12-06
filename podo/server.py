"""Máy chủ HTTP đa luồng phục vụ REST API và tệp tĩnh cho PODO-full."""

from __future__ import annotations

import json
import mimetypes
import re
import socket
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from .analytics import compute_analytics
from .config import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    MAX_BODY_BYTES,
    SERVICE_NAME,
    STATIC_DIR,
)
from .db import Database
from .repository import ApiError, Repository, parse_query_int

# Đảm bảo MIME types chuẩn trên Windows (tránh trường hợp registry trả text/plain cho .js/.css)
mimetypes.init()
mimetypes.add_type("text/html; charset=utf-8", ".html")
mimetypes.add_type("text/css; charset=utf-8", ".css")
mimetypes.add_type("application/javascript; charset=utf-8", ".js")
mimetypes.add_type("application/json; charset=utf-8", ".json")
mimetypes.add_type("image/svg+xml", ".svg")

PROJECTS_ID_RE = re.compile(r"^/api/projects/(\d+)$")
TAGS_ID_RE = re.compile(r"^/api/tags/(\d+)$")
TASKS_ID_RE = re.compile(r"^/api/tasks/(\d+)$")
SESSIONS_ID_RE = re.compile(r"^/api/sessions/(\d+)$")


class PodoHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer gắn Database, Repository và thư mục tĩnh."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        RequestHandlerClass: type[BaseHTTPRequestHandler],
        *,
        db: Database,
        repo: Repository,
        static_dir: Path,
        quiet: bool = False,
    ) -> None:
        self.db = db
        self.repo = repo
        self.static_dir = static_dir.resolve()
        self.quiet = quiet
        super().__init__(server_address, RequestHandlerClass)


class PodoRequestHandler(BaseHTTPRequestHandler):
    """Bộ xử lý HTTP cho REST API (/api/*) và tệp tĩnh (static/)."""

    server: PodoHTTPServer
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    # ------------------------------------------------------------------
    # Response helpers
    # ------------------------------------------------------------------

    def _prepare_body_framing_before_response(self) -> None:
        """Đảm bảo phần body của request hiện tại được xả sạch hoặc đánh dấu đóng kết nối."""
        if getattr(self, "_body_consumed", False):
            return

        te = self.headers.get("Transfer-Encoding")
        if te and te.strip().lower() != "identity":
            self.close_connection = True
            return

        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            self._body_consumed = True
            return

        try:
            cl = int(raw_len.strip())
        except ValueError:
            self.close_connection = True
            return

        if cl < 0:
            self.close_connection = True
        elif cl == 0:
            self._body_consumed = True
        elif cl <= MAX_BODY_BYTES:
            drained = self._drain_unread_body(cl)
            if drained == cl:
                self._body_consumed = True
            else:
                self.close_connection = True
        else:
            self.close_connection = True
            if getattr(self, "_drain_limit", 0) == 0:
                self._drain_limit = min(cl, 4 * MAX_BODY_BYTES)

    def _send_bytes(self, status: int, content_type: str, payload: bytes, extra_headers: dict[str, str] | None = None) -> None:
        try:
            self._prepare_body_framing_before_response()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            has_connection_header = False
            if extra_headers:
                for k, v in extra_headers.items():
                    if k.lower() == "connection":
                        has_connection_header = True
                    self.send_header(k, v)
            if self.close_connection and not has_connection_header:
                self.send_header("Connection", "close")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
            self.wfile.flush()
            drain_limit = getattr(self, "_drain_limit", 0)
            if self.close_connection and drain_limit > 0 and not getattr(self, "_body_consumed", False):
                self._drain_limit = 0
                self._drain_unread_body(drain_limit)
            if self.close_connection:
                try:
                    self.connection.shutdown(socket.SHUT_WR)
                except OSError:
                    pass
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass

    def _drain_unread_body(self, max_bytes: int) -> int:
        """Xả phần body chưa đọc trong giới hạn an toàn để tránh TCP RST trên Windows."""
        drained = 0
        prev_timeout: float | None = None
        got_timeout = False
        try:
            prev_timeout = self.connection.gettimeout()
            got_timeout = True
            self.connection.settimeout(0.25)
            while drained < max_bytes:
                chunk = self.rfile.read(min(65536, max_bytes - drained))
                if not chunk:
                    break
                drained += len(chunk)
        except (OSError, ValueError):
            pass
        finally:
            if got_timeout:
                try:
                    self.connection.settimeout(prev_timeout)
                except OSError:
                    pass
        return drained

    def _send_json(self, status: int, data: Any, extra_headers: dict[str, str] | None = None) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", raw, extra_headers=extra_headers)

    def _send_error_json(
        self,
        status: int,
        code: str,
        message: str,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self._send_json(status, {"error": message, "code": code}, extra_headers=extra_headers)

    def _read_json_body(self) -> dict[str, Any]:
        raw_len = self.headers.get("Content-Length")
        if raw_len is None:
            self.close_connection = True
            raise ApiError(400, "validation_error", "Thiếu header Content-Length hợp lệ.")
        try:
            content_length = int(raw_len.strip())
        except ValueError as exc:
            self.close_connection = True
            raise ApiError(400, "validation_error", "Giá trị header Content-Length không hợp lệ.") from exc

        if content_length < 0:
            self.close_connection = True
            raise ApiError(400, "validation_error", "Giá trị header Content-Length không được âm.")
        if content_length > MAX_BODY_BYTES:
            self.close_connection = True
            self._drain_limit = min(content_length, 4 * MAX_BODY_BYTES)
            raise ApiError(
                413,
                "payload_too_large",
                "Dữ liệu gửi lên vượt quá giới hạn tối đa 1 MB.",
            )
        if content_length == 0:
            self._body_consumed = True
            raise ApiError(400, "validation_error", "Nội dung JSON không được để trống.")

        raw_bytes = self.rfile.read(content_length)
        if len(raw_bytes) != content_length:
            self.close_connection = True
            raise ApiError(400, "validation_error", "Dữ liệu gửi lên không đầy đủ.")
        self._body_consumed = True

        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ApiError(400, "validation_error", "Nội dung yêu cầu phải được mã hóa UTF-8.") from exc

        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ApiError(400, "validation_error", "Định dạng JSON không hợp lệ.") from exc

        if not isinstance(parsed, dict):
            raise ApiError(400, "validation_error", "Dữ liệu JSON phải là một đối tượng (object).")
        return parsed

    # ------------------------------------------------------------------
    # HTTP verbs
    # ------------------------------------------------------------------

    def do_GET(self) -> None:
        self._handle_request("GET")

    def do_POST(self) -> None:
        self._handle_request("POST")

    def do_PUT(self) -> None:
        self._handle_request("PUT")

    def do_PATCH(self) -> None:
        self._handle_request("PATCH")

    def do_DELETE(self) -> None:
        self._handle_request("DELETE")

    def do_HEAD(self) -> None:
        self._handle_request("HEAD")

    def do_OPTIONS(self) -> None:
        self._handle_request("OPTIONS")

    # ------------------------------------------------------------------
    # Routing
    # ------------------------------------------------------------------

    def _handle_request(self, method: str) -> None:
        self._drain_limit = 0
        self._body_consumed = False
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = parse_qs(parsed.query, keep_blank_values=True)

        try:
            if path == "/api" or path.startswith("/api/"):
                self._dispatch_api(method, path, query)
            else:
                self._serve_static(method, parsed.path)
        except ApiError as exc:
            self._send_error_json(exc.status, exc.code, exc.message)
        except Exception:
            self._send_error_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "internal_error",
                "Đã xảy ra lỗi hệ thống nội bộ.",
            )

    def _method_not_allowed(self, allowed: tuple[str, ...]) -> None:
        self._send_error_json(
            HTTPStatus.METHOD_NOT_ALLOWED,
            "method_not_allowed",
            "Phương thức HTTP không được hỗ trợ cho đường dẫn này.",
            extra_headers={"Allow": ", ".join(allowed)},
        )

    @staticmethod
    def _first_param(query: dict[str, list[str]], key: str) -> str | None:
        values = query.get(key)
        if not values:
            return None
        return values[0]

    def _dispatch_api(self, method: str, path: str, query: dict[str, list[str]]) -> None:
        repo = self.server.repo

        if path == "/api/health":
            if method != "GET":
                self._method_not_allowed(("GET",))
                return
            db_ready = self.server.db.is_ready()
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "ok" if db_ready else "error",
                    "service": SERVICE_NAME,
                    "db_ready": db_ready,
                },
            )
            return

        if path == "/api/settings":
            if method == "GET":
                self._send_json(HTTPStatus.OK, repo.get_settings())
                return
            if method == "PUT":
                body = self._read_json_body()
                self._send_json(HTTPStatus.OK, repo.update_settings(body))
                return
            self._method_not_allowed(("GET", "PUT"))
            return

        if path == "/api/projects":
            if method == "GET":
                self._send_json(HTTPStatus.OK, {"projects": repo.list_projects()})
                return
            if method == "POST":
                body = self._read_json_body()
                self._send_json(HTTPStatus.CREATED, repo.create_project(body))
                return
            self._method_not_allowed(("GET", "POST"))
            return

        m_proj = PROJECTS_ID_RE.match(path)
        if m_proj:
            if method != "DELETE":
                self._method_not_allowed(("DELETE",))
                return
            project_id = int(m_proj.group(1))
            if project_id < 1:
                raise ApiError(400, "validation_error", "Mã dự án phải là số nguyên dương.")
            self._send_json(HTTPStatus.OK, repo.delete_project(project_id))
            return

        if path == "/api/tags":
            if method == "GET":
                self._send_json(HTTPStatus.OK, {"tags": repo.list_tags()})
                return
            if method == "POST":
                body = self._read_json_body()
                self._send_json(HTTPStatus.CREATED, repo.create_tag(body))
                return
            self._method_not_allowed(("GET", "POST"))
            return

        m_tag = TAGS_ID_RE.match(path)
        if m_tag:
            if method != "DELETE":
                self._method_not_allowed(("DELETE",))
                return
            tag_id = int(m_tag.group(1))
            if tag_id < 1:
                raise ApiError(400, "validation_error", "Mã thẻ phải là số nguyên dương.")
            self._send_json(HTTPStatus.OK, repo.delete_tag(tag_id))
            return

        if path == "/api/tasks":
            if method == "GET":
                done_param = self._first_param(query, "done") or "all"
                raw_pid = self._first_param(query, "project_id")
                project_id = (
                    parse_query_int(raw_pid, "project_id", min_val=1)
                    if raw_pid is not None and raw_pid != ""
                    else None
                )
                tag_param = self._first_param(query, "tag")
                tasks = repo.list_tasks(done=done_param, project_id=project_id, tag=tag_param)
                self._send_json(HTTPStatus.OK, {"tasks": tasks})
                return
            if method == "POST":
                body = self._read_json_body()
                self._send_json(HTTPStatus.CREATED, repo.create_task(body))
                return
            if method == "DELETE":
                done_param = self._first_param(query, "done")
                if done_param is None or done_param.strip().lower() != "true":
                    raise ApiError(
                        400,
                        "validation_error",
                        "Để xóa các công việc đã hoàn thành, cần truyền tham số '?done=true'.",
                    )
                self._send_json(HTTPStatus.OK, repo.delete_completed_tasks())
                return
            self._method_not_allowed(("GET", "POST", "DELETE"))
            return

        m_task = TASKS_ID_RE.match(path)
        if m_task:
            task_id = int(m_task.group(1))
            if task_id < 1:
                raise ApiError(400, "validation_error", "Mã công việc phải là số nguyên dương.")
            if method == "PATCH":
                body = self._read_json_body()
                self._send_json(HTTPStatus.OK, repo.update_task(task_id, body))
                return
            if method == "DELETE":
                self._send_json(HTTPStatus.OK, repo.delete_task(task_id))
                return
            self._method_not_allowed(("PATCH", "DELETE"))
            return

        if path == "/api/sessions":
            if method == "GET":
                date_param = self._first_param(query, "date")
                start_param = self._first_param(query, "start_date")
                end_param = self._first_param(query, "end_date")
                mode_param = self._first_param(query, "mode")
                raw_pid = self._first_param(query, "project_id")
                project_id = (
                    parse_query_int(raw_pid, "project_id", min_val=1)
                    if raw_pid is not None and raw_pid != ""
                    else None
                )
                tag_param = self._first_param(query, "tag")
                raw_limit = self._first_param(query, "limit")
                limit = (
                    parse_query_int(raw_limit, "limit", min_val=1, max_val=500)
                    if raw_limit is not None and raw_limit != ""
                    else 50
                )
                result = repo.list_sessions(
                    session_date=date_param if date_param else None,
                    start_date=start_param if start_param else None,
                    end_date=end_param if end_param else None,
                    mode=mode_param if mode_param else None,
                    project_id=project_id,
                    tag=tag_param if tag_param else None,
                    limit=limit,
                )
                self._send_json(HTTPStatus.OK, result)
                return
            if method == "POST":
                body = self._read_json_body()
                self._send_json(HTTPStatus.CREATED, repo.create_session(body))
                return
            self._method_not_allowed(("GET", "POST"))
            return

        m_session = SESSIONS_ID_RE.match(path)
        if m_session:
            if method != "DELETE":
                self._method_not_allowed(("DELETE",))
                return
            session_id = int(m_session.group(1))
            if session_id < 1:
                raise ApiError(400, "validation_error", "Mã phiên phải là số nguyên dương.")
            self._send_json(HTTPStatus.OK, repo.delete_session(session_id))
            return

        if path in ("/api/analytics", "/api/analytics/weekly", "/api/analytics/monthly"):
            if method != "GET":
                self._method_not_allowed(("GET",))
                return
            if path == "/api/analytics/weekly":
                period = "week"
            elif path == "/api/analytics/monthly":
                period = "month"
            else:
                period = self._first_param(query, "period") or "week"

            date_param = self._first_param(query, "date")
            range_param = self._first_param(query, "range")
            report = compute_analytics(
                self.server.db,
                period=period,
                ref_date_str=date_param if date_param else None,
                range_mode=range_param if range_param else None,
            )
            self._send_json(HTTPStatus.OK, report)
            return

        raise ApiError(404, "not_found", f"Không tìm thấy đường dẫn API '{path}'.")

    # ------------------------------------------------------------------
    # Static file serving with path traversal protection
    # ------------------------------------------------------------------

    def _serve_static(self, method: str, raw_url_path: str) -> None:
        if method not in ("GET", "HEAD"):
            self._method_not_allowed(("GET", "HEAD"))
            return

        decoded_path = unquote(raw_url_path)
        if "\x00" in decoded_path or "\\" in decoded_path:
            raise ApiError(403, "forbidden", "Đường dẫn tệp không hợp lệ.")

        if decoded_path in ("", "/"):
            rel_path = "index.html"
        else:
            rel_path = decoded_path.lstrip("/")

        segments = [seg for seg in rel_path.split("/") if seg != ""]
        if any(seg in (".", "..") for seg in segments):
            raise ApiError(403, "forbidden", "Không được phép truy cập ngoài thư mục tĩnh.")

        static_root = self.server.static_dir
        candidate = (static_root / "/".join(segments)).resolve()
        if not candidate.is_relative_to(static_root):
            raise ApiError(403, "forbidden", "Không được phép truy cập ngoài thư mục tĩnh.")

        if not candidate.exists():
            raise ApiError(404, "not_found", "Không tìm thấy tệp tĩnh yêu cầu.")
        if candidate.is_dir():
            raise ApiError(403, "forbidden", "Không được phép liệt kê thư mục.")

        content_type, _ = mimetypes.guess_type(str(candidate))
        if not content_type:
            content_type = "application/octet-stream"
        elif content_type == "text/html":
            content_type = "text/html; charset=utf-8"
        elif content_type == "text/css":
            content_type = "text/css; charset=utf-8"
        elif content_type in ("application/javascript", "text/javascript"):
            content_type = "application/javascript; charset=utf-8"

        data = candidate.read_bytes()
        self._send_bytes(HTTPStatus.OK, content_type, data)


def create_server(
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    db_path: str | Path | None = None,
    static_dir: str | Path | None = None,
    *,
    quiet: bool = True,
) -> PodoHTTPServer:
    """Khởi tạo thực thể PodoHTTPServer sẵn sàng phục vụ (hỗ trợ port=0 cho kiểm thử)."""
    db = Database(db_path)
    repo = Repository(db)
    resolved_static = Path(static_dir).resolve() if static_dir is not None else STATIC_DIR.resolve()
    return PodoHTTPServer(
        (host, port),
        PodoRequestHandler,
        db=db,
        repo=repo,
        static_dir=resolved_static,
        quiet=quiet,
    )
