"""Adversarial, concurrency, and boundary regression tests for PODO-full."""

from __future__ import annotations

import http.client
import json
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor, as_completed

from tests.helpers import LiveTestServer


class TestAdversarialRegression(unittest.TestCase):
    def setUp(self) -> None:
        self.srv = LiveTestServer().start()

    def tearDown(self) -> None:
        self.srv.cleanup()

    def test_concurrent_tasks_and_sessions_writes_no_lock_errors(self) -> None:
        n_threads = 10
        ops_per_thread = 8

        def worker(tid: int) -> list[tuple[str, int, object]]:
            errs: list[tuple[str, int, object]] = []
            task_ids: list[int] = []
            for i in range(ops_per_thread):
                st, _, data = self.srv.post(
                    "/api/tasks",
                    {
                        "title": f"Task T{tid}-{i}",
                        "project_name": f"Proj-{tid % 3}",
                        "tags": ["concurrent", f"tag-{tid % 4}"],
                        "estimated_pomodoros": 2,
                    },
                )
                if st != 201:
                    errs.append(("task", st, data))
                else:
                    task_ids.append(data["id"])

            for i in range(ops_per_thread):
                tid_arg = task_ids[i % len(task_ids)] if task_ids else None
                st, _, data = self.srv.post(
                    "/api/sessions",
                    {
                        "mode": "focus",
                        "duration_minutes": 25,
                        "session_date": "2026-12-05",
                        "task_id": tid_arg,
                    },
                )
                if st != 201:
                    errs.append(("session", st, data))
            return errs

        all_errs: list[tuple[str, int, object]] = []
        with ThreadPoolExecutor(max_workers=n_threads) as pool:
            futures = [pool.submit(worker, tid) for tid in range(n_threads)]
            for fut in as_completed(futures):
                all_errs.extend(fut.result())

        self.assertEqual(all_errs, [], f"Concurrent write errors: {all_errs}")

        conn = sqlite3.connect(str(self.srv.db_path))
        try:
            task_count = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
            sess_count = conn.execute("SELECT COUNT(*) FROM focus_sessions").fetchone()[0]
        finally:
            conn.close()

        self.assertEqual(task_count, n_threads * ops_per_thread)
        self.assertEqual(sess_count, n_threads * ops_per_thread)

    def test_boundary_dates_leap_year_and_bool_int_rejection(self) -> None:
        # Leap year Feb vs non-leap year Feb
        st24, _, d24 = self.srv.get("/api/analytics?period=month&date=2024-02-15")
        st26, _, d26 = self.srv.get("/api/analytics?period=month&date=2026-02-15")
        self.assertEqual(st24, 200)
        self.assertEqual(d24["days_count"], 29)
        self.assertEqual(d24["end_date"], "2024-02-29")
        self.assertEqual(st26, 200)
        self.assertEqual(d26["days_count"], 28)
        self.assertEqual(d26["end_date"], "2026-02-28")

        # Invalid calendar dates -> 400
        for bad_date in ("2026-02-30", "2025-02-29", "2026-13-01"):
            st, _, _ = self.srv.get(f"/api/analytics?period=week&date={bad_date}")
            self.assertEqual(st, 400)
            st2, _, _ = self.srv.post(
                "/api/sessions",
                {"mode": "focus", "duration_minutes": 25, "session_date": bad_date},
            )
            self.assertEqual(st2, 400)

        # Bool passed as int -> 400
        for method, path, payload in (
            ("PUT", "/api/settings", {"focus_minutes": True}),
            ("POST", "/api/tasks", {"title": "Bool est", "estimated_pomodoros": False}),
            ("POST", "/api/tasks", {"title": "Bool pid", "project_id": True}),
            ("POST", "/api/sessions", {"mode": "focus", "duration_minutes": True}),
            ("POST", "/api/sessions", {"mode": "focus", "duration_seconds": False}),
            ("POST", "/api/sessions", {"mode": "focus", "duration_minutes": 25, "task_id": True}),
        ):
            st, _, _ = self.srv.request(method, path, body=payload)
            self.assertEqual(st, 400, f"Bool int not rejected: {method} {path} {payload}")

    def test_tag_case_collisions_path_traversal_and_task_errors(self) -> None:
        st, _, _ = self.srv.post("/api/tags", {"name": "Python"})
        self.assertEqual(st, 201)
        st_dup, _, _ = self.srv.post("/api/tags", {"name": "python"})
        self.assertEqual(st_dup, 409)

        st_t, _, task = self.srv.post("/api/tasks", {"title": "Tag Case", "tags": ["python", "PYTHON"]})
        self.assertEqual(st_t, 201)
        self.assertEqual(task["tags"], ["Python"])

        st_s1, _, s1 = self.srv.post(
            "/api/sessions",
            {"mode": "focus", "duration_minutes": 25, "session_date": "2026-10-10", "tags": ["python"]},
        )
        st_s2, _, s2 = self.srv.post(
            "/api/sessions",
            {"mode": "focus", "duration_minutes": 25, "session_date": "2026-10-11", "tags": ["PYTHON"]},
        )
        self.assertEqual(st_s1, 201)
        self.assertEqual(st_s2, 201)
        self.assertEqual(s1["tags"], ["Python"])
        self.assertEqual(s2["tags"], ["Python"])

        st_an, _, an = self.srv.get("/api/analytics?period=month&date=2026-10-15")
        self.assertEqual(st_an, 200)
        py_rows = [t for t in an["by_tag"] if t["tag_name"].lower() == "python"]
        self.assertEqual(len(py_rows), 1)
        self.assertEqual(py_rows[0]["tag_name"], "Python")
        self.assertEqual(py_rows[0]["sessions"], 2)

        # PATCH with nonexistent project_id -> 404
        st_p404, _, _ = self.srv.patch(f"/api/tasks/{task['id']}", {"project_id": 999999})
        self.assertEqual(st_p404, 404)

        # DELETE /api/tasks without ?done=true -> 400
        st_del, _, _ = self.srv.delete("/api/tasks")
        self.assertEqual(st_del, 400)

        # Path traversal variants -> 403/404
        host, port = self.srv.server.server_address[:2]
        for bad_path in ("/%2e%2e/app.py", "/..\\app.py", "/styles.css%00.txt"):
            conn = http.client.HTTPConnection(host, port, timeout=5.0)
            try:
                conn.request("GET", bad_path)
                resp = conn.getresponse()
                resp.read()
                self.assertIn(resp.status, (403, 404), f"{bad_path} returned {resp.status}")
            finally:
                conn.close()

    def test_analytics_top_level_previous_period_present(self) -> None:
        st, _, data = self.srv.get("/api/analytics?period=week&date=2026-12-05")
        self.assertEqual(st, 200)
        self.assertIn("previous_period", data)
        self.assertIn("total_sessions", data["previous_period"])

    def test_oversized_413_does_not_corrupt_http_keepalive_connection(self) -> None:
        host, port = self.srv.server.server_address[:2]
        big_body = b'{"title":"' + (b"a" * (1_048_576 + 10)) + b'"}'

        conn = http.client.HTTPConnection(host, port, timeout=5.0)
        try:
            conn.request(
                "POST",
                "/api/tasks",
                body=big_body,
                headers={"Content-Type": "application/json"},
            )
            r1 = conn.getresponse()
            r1.read()
            self.assertEqual(r1.status, 413)

            # Either server sent Connection: close (so http.client auto-closes/reconnects)
            # OR drained the unread payload so a follow-up request succeeds cleanly with 200.
            conn.request("GET", "/api/health")
            r2 = conn.getresponse()
            raw2 = r2.read().decode("utf-8", errors="replace")
            self.assertEqual(r2.status, 200, f"Follow-up GET failed after 413: {r2.status} {raw2[:200]}")
            body2 = json.loads(raw2)
            self.assertEqual(body2["status"], "ok")
        finally:
            conn.close()

    def test_405_with_body_does_not_reset_or_corrupt_connection(self) -> None:
        # 1) Keep-alive HTTP/1.1: PUT /api/health with body -> 405, followed by GET /api/health -> 200
        host, port = self.srv.server.server_address[:2]
        conn = http.client.HTTPConnection(host, port, timeout=5.0)
        try:
            conn.request("PUT", "/api/health", body=b"{}", headers={"Content-Type": "application/json"})
            r1 = conn.getresponse()
            r1.read()
            self.assertEqual(r1.status, 405)

            conn.request("GET", "/api/health")
            r2 = conn.getresponse()
            raw2 = r2.read().decode("utf-8", errors="replace")
            self.assertEqual(r2.status, 200, f"Follow-up GET failed after 405 with body: {r2.status} {raw2[:200]}")
        finally:
            conn.close()

        # 2) urllib (Connection: close): repeated PUT /api/health with body must never raise WinError 10053
        for _ in range(15):
            st, _, _ = self.srv.put("/api/health", {})
            self.assertEqual(st, 405)


if __name__ == "__main__":
    unittest.main()
