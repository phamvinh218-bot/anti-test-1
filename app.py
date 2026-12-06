"""Điểm khởi chạy dòng lệnh cho máy chủ PODO-full."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from podo.config import DEFAULT_HOST, resolve_db_path, resolve_port
from podo.server import create_server


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Khởi chạy máy chủ web Pomodoro & Phân tích Năng suất (PODO-full).",
    )
    parser.add_argument(
        "--host",
        default=DEFAULT_HOST,
        help=f"Địa chỉ host lắng nghe (mặc định: {DEFAULT_HOST}).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Cổng HTTP lắng nghe (mặc định: biến môi trường PODO_PORT hoặc 8765).",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Đường dẫn tệp SQLite (mặc định: biến môi trường PODO_DB_PATH hoặc data/podo.db).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    args = parse_args(argv)
    port = resolve_port(args.port)
    db_path: Path = resolve_db_path(args.db)

    server = create_server(
        host=args.host,
        port=port,
        db_path=db_path,
        quiet=False,
    )
    actual_host, actual_port = server.server_address[:2]
    print(f"PODO-full đang chạy tại: http://{actual_host}:{actual_port}")
    print(f"Cơ sở dữ liệu SQLite: {db_path}")
    print("Nhấn Ctrl+C để dừng máy chủ.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nĐang dừng máy chủ PODO-full...")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
