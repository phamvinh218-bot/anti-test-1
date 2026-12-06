"""Cấu hình mặc định và hằng số cho ứng dụng PODO-full."""

from __future__ import annotations

import os
import re
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "podo.db"
STATIC_DIR = PROJECT_ROOT / "static"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
SERVICE_NAME = "podo-full"

MAX_BODY_BYTES = 1_048_576  # 1 MB

MIN_DURATION_MINUTES = 1
MAX_DURATION_MINUTES = 180
MIN_DURATION_SECONDS = 1
MAX_DURATION_SECONDS = 10_800

MIN_ESTIMATED_POMODOROS = 1
MAX_ESTIMATED_POMODOROS = 50

MAX_PROJECT_NAME_LENGTH = 80
MAX_TAG_NAME_LENGTH = 40
MAX_TASK_TITLE_LENGTH = 160
MAX_NOTES_LENGTH = 1000

DEFAULT_PROJECT_COLOR = "#d95d39"
UNCATEGORIZED_PROJECT_NAME = "Không phân loại"
UNCATEGORIZED_PROJECT_COLOR = "#78716c"

HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

VALID_MODES = ("focus", "short", "long")
MODE_ALIASES = {
    "focus": "focus",
    "short": "short",
    "short_break": "short",
    "long": "long",
    "long_break": "long",
}
VALID_THEMES = ("light", "dark")

VIETNAMESE_WEEKDAYS = {
    0: "Thứ 2",
    1: "Thứ 3",
    2: "Thứ 4",
    3: "Thứ 5",
    4: "Thứ 6",
    5: "Thứ 7",
    6: "Chủ nhật",
}

SHORT_WEEKDAYS = {
    0: "T2",
    1: "T3",
    2: "T4",
    3: "T5",
    4: "T6",
    5: "T7",
    6: "CN",
}


def resolve_db_path(cli_db: str | Path | None = None) -> Path:
    """Xác định đường dẫn tệp SQLite theo tham số CLI, biến môi trường hoặc mặc định."""
    if cli_db is not None and str(cli_db).strip():
        return Path(cli_db).expanduser().resolve()
    env_db = os.environ.get("PODO_DB_PATH", "").strip()
    if env_db:
        return Path(env_db).expanduser().resolve()
    return DEFAULT_DB_PATH.resolve()


def resolve_port(cli_port: int | None = None) -> int:
    """Xác định cổng lắng nghe theo tham số CLI, biến môi trường PODO_PORT hoặc mặc định."""
    if cli_port is not None:
        return cli_port
    env_port = os.environ.get("PODO_PORT", "").strip()
    if env_port:
        try:
            port = int(env_port)
            if 0 <= port <= 65535:
                return port
        except ValueError:
            pass
    return DEFAULT_PORT
