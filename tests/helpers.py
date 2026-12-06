"""Test harness running a real ThreadingHTTPServer against a temporary SQLite DB."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


class LiveTestServer:
    """Manages a temporary SQLite file and a real ThreadingHTTPServer on port 0."""

    def __init__(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory(prefix="podo_test_")
        self.tmp_path = Path(self._tmp_dir.name)
        self.db_path = self.tmp_path / "podo_test.db"
        self.server = None
        self._thread: Optional[threading.Thread] = None
        self.base_url: str = ""

    def start(self) -> "LiveTestServer":
        if self.server is not None:
            raise RuntimeError("Test server is already running")

        from podo.server import create_server

        self.server = create_server(
            host="127.0.0.1",
            port=0,
            db_path=self.db_path,
        )
        host, port = self.server.server_address[:2]
        self.base_url = f"http://{host}:{port}"
        self._thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.05},
            daemon=True,
        )
        self._thread.start()
        return self

    def stop(self) -> None:
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None

    def restart(self) -> "LiveTestServer":
        """Stop the current HTTP server and start a fresh one on the same SQLite DB."""
        self.stop()
        return self.start()

    def cleanup(self) -> None:
        self.stop()
        self._tmp_dir.cleanup()

    def __enter__(self) -> "LiveTestServer":
        return self.start()

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.cleanup()

    def raw_request(
        self,
        method: str,
        path: str,
        raw_body: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], Any]:
        if not self.base_url:
            raise RuntimeError("Test server is not started")

        url = f"{self.base_url}{path}"
        req_headers = dict(headers or {})
        req = urllib.request.Request(url, data=raw_body, headers=req_headers, method=method)

        try:
            with urllib.request.urlopen(req, timeout=10.0) as resp:
                status = resp.status
                resp_headers = {k.lower(): v for k, v in resp.headers.items()}
                payload = resp.read()
        except urllib.error.HTTPError as err:
            status = err.code
            resp_headers = {k.lower(): v for k, v in err.headers.items()}
            payload = err.read()

        text = payload.decode("utf-8", errors="replace")
        content_type = resp_headers.get("content-type", "")
        if "application/json" in content_type or text.lstrip().startswith(("{", "[")):
            try:
                return status, resp_headers, json.loads(text)
            except json.JSONDecodeError:
                return status, resp_headers, text
        return status, resp_headers, text

    def request(
        self,
        method: str,
        path: str,
        body: Any = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], Any]:
        req_headers = dict(headers or {})
        raw_body: Optional[bytes] = None
        if body is not None:
            raw_body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json; charset=utf-8")
        return self.raw_request(method, path, raw_body=raw_body, headers=req_headers)

    def get(self, path: str, headers: Optional[Dict[str, str]] = None) -> Tuple[int, Dict[str, str], Any]:
        return self.request("GET", path, headers=headers)

    def post(
        self,
        path: str,
        body: Any = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], Any]:
        return self.request("POST", path, body=body, headers=headers)

    def put(
        self,
        path: str,
        body: Any = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], Any]:
        return self.request("PUT", path, body=body, headers=headers)

    def patch(
        self,
        path: str,
        body: Any = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], Any]:
        return self.request("PATCH", path, body=body, headers=headers)

    def delete(
        self,
        path: str,
        headers: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, Dict[str, str], Any]:
        return self.request("DELETE", path, headers=headers)
