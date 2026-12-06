"""Black-box acceptance tests for Focus Sessions, Server Restart Persistence, and Snapshot Integrity."""

from __future__ import annotations

import datetime as dt
import unittest

from tests.helpers import LiveTestServer


class TestSessionsAndPersistence(unittest.TestCase):
    def setUp(self) -> None:
        self.srv = LiveTestServer().start()

    def tearDown(self) -> None:
        self.srv.cleanup()

    def test_sessions_inheritance_derivation_and_break_exclusion(self) -> None:
        today_str = dt.date.today().isoformat()

        # Seed canonical tag + task with project and tags
        st, _, _ = self.srv.post("/api/tags", {"name": "DeepWork"})
        self.assertEqual(st, 201)

        st, _, task = self.srv.post(
            "/api/tasks",
            {
                "title": "Thiết kế schema SQLite",
                "project_name": "Backend Core",
                "tags": ["deepwork", "sqlite"],
                "estimated_pomodoros": 4,
            },
        )
        self.assertEqual(st, 201)

        # 1. Focus session with task_id -> inherits project & tags, derives duration_seconds
        st, _, s1 = self.srv.post(
            "/api/sessions",
            {
                "mode": "focus",
                "duration_minutes": 25,
                "session_date": today_str,
                "completed_at": f"{today_str}T10:25:00",
                "task_id": task["id"],
                "notes": "Phiên 1",
            },
        )
        self.assertEqual(st, 201)
        self.assertEqual(s1["mode"], "focus")
        self.assertEqual(s1["duration_minutes"], 25)
        self.assertEqual(s1["duration_seconds"], 1500)
        self.assertEqual(s1["task_id"], task["id"])
        self.assertEqual(s1["task_title"], "Thiết kế schema SQLite")
        self.assertEqual(s1["project_id"], task["project"]["id"])
        self.assertEqual(s1["project_name"], "Backend Core")
        self.assertEqual(set(s1["tags"]), {"DeepWork", "sqlite"})

        # 2. Focus session with explicit empty tags=[] -> must NOT inherit task tags
        st, _, s2 = self.srv.post(
            "/api/sessions",
            {
                "mode": "focus",
                "duration_seconds": 1800,
                "session_date": today_str,
                "completed_at": f"{today_str}T11:30:00",
                "task_id": task["id"],
                "tags": [],
            },
        )
        self.assertEqual(st, 201)
        self.assertEqual(s2["duration_minutes"], 30)
        self.assertEqual(s2["duration_seconds"], 1800)
        self.assertEqual(s2["project_name"], "Backend Core")
        self.assertEqual(s2["tags"], [])

        # 3. Focus session without task_id, using explicit project_name + tags
        st, _, s3 = self.srv.post(
            "/api/sessions",
            {
                "mode": "focus",
                "duration_minutes": 45,
                "session_date": today_str,
                "completed_at": f"{today_str}T14:45:00",
                "project_name": "Học thuật",
                "tags": ["research", "deepwork"],
            },
        )
        self.assertEqual(st, 201)
        self.assertIsNone(s3["task_id"])
        self.assertEqual(s3["project_name"], "Học thuật")
        self.assertIn("DeepWork", s3["tags"])
        self.assertIn("research", s3["tags"])

        # 4. Break sessions (short, long, short_break, long_break) excluded from focus counts
        st, _, b1 = self.srv.post(
            "/api/sessions",
            {
                "mode": "short_break",
                "duration_minutes": 5,
                "session_date": today_str,
                "completed_at": f"{today_str}T10:30:00",
                "task_id": task["id"],
            },
        )
        self.assertEqual(st, 201)
        self.assertEqual(b1["mode"], "short")

        st, _, b2 = self.srv.post(
            "/api/sessions",
            {
                "mode": "long_break",
                "duration_minutes": 15,
                "session_date": today_str,
                "completed_at": f"{today_str}T12:00:00",
            },
        )
        self.assertEqual(st, 201)
        self.assertEqual(b2["mode"], "long")

        # Task completed_pomodoros only counts focus sessions (s1 + s2 = 2)
        st, _, task_list = self.srv.get("/api/tasks")
        self.assertEqual(st, 200)
        self.assertEqual(task_list["tasks"][0]["completed_pomodoros"], 2)

        # GET /api/sessions today_summary only counts focus sessions (s1 + s2 + s3 = 3, 25+30+45 = 100 mins)
        st, _, sessions_resp = self.srv.get("/api/sessions")
        self.assertEqual(st, 200)
        self.assertEqual(len(sessions_resp["sessions"]), 5)
        self.assertEqual(sessions_resp["today_summary"]["date"], today_str)
        self.assertEqual(sessions_resp["today_summary"]["focus_sessions"], 3)
        self.assertEqual(sessions_resp["today_summary"]["focus_minutes"], 100)

        # Filter GET /api/sessions?mode=focus
        st, _, focus_only = self.srv.get("/api/sessions?mode=focus")
        self.assertEqual(st, 200)
        self.assertEqual(len(focus_only["sessions"]), 3)

        # Validation failures -> 400 / 404
        invalid_sessions = [
            {"mode": "focus"},  # missing duration
            {"mode": "focus", "duration_minutes": True},
            {"mode": "focus", "duration_seconds": False},
            {"mode": "focus", "duration_minutes": 0},
            {"mode": "focus", "duration_minutes": 181},
            {"mode": "focus", "duration_minutes": 25, "task_id": True},
            {"mode": "focus", "duration_minutes": 25, "project_id": False},
            {"mode": "invalid_mode", "duration_minutes": 25},
            {"mode": "focus", "duration_minutes": 25, "session_date": "2026-02-30"},
            {"mode": "focus", "duration_minutes": 25, "completed_at": "2026-02-30T10:00:00"},
            {"mode": "focus", "duration_minutes": 25, "started_at": "2026-02-30T09:35:00"},
        ]
        for bad in invalid_sessions:
            s, _, err = self.srv.post("/api/sessions", bad)
            self.assertEqual(s, 400, f"Expected 400 for {bad}, got {s}: {err}")
            self.assertIn("error", err)

        st, _, _ = self.srv.post(
            "/api/sessions", {"mode": "focus", "duration_minutes": 25, "task_id": 99999}
        )
        self.assertEqual(st, 404)

        st, _, _ = self.srv.post(
            "/api/sessions", {"mode": "focus", "duration_minutes": 25, "project_id": 99999}
        )
        self.assertEqual(st, 404)

        # Delete a session
        st, _, del_res = self.srv.delete(f"/api/sessions/{b2['id']}")
        self.assertEqual(st, 200)
        self.assertIs(del_res["deleted"], True)

        st, _, _ = self.srv.delete(f"/api/sessions/{b2['id']}")
        self.assertEqual(st, 404)

    def test_server_restart_persistence(self) -> None:
        # 1. Configure settings
        st, _, _ = self.srv.put(
            "/api/settings",
            {"focus_minutes": 50, "short_minutes": 10, "long_minutes": 20, "sound_enabled": False, "theme": "dark"},
        )
        self.assertEqual(st, 200)

        # 2. Create project, tag, tasks, and sessions
        st, _, proj = self.srv.post(
            "/api/projects", {"name": "Dự án Alpha", "color": "#4a7c9b"}
        )
        self.assertEqual(st, 201)

        st, _, t_open = self.srv.post(
            "/api/tasks",
            {
                "title": "Tính năng A",
                "project_id": proj["id"],
                "tags": ["api", "quan-trọng"],
                "estimated_pomodoros": 3,
            },
        )
        self.assertEqual(st, 201)

        st, _, t_done = self.srv.post(
            "/api/tasks",
            {"title": "Tính năng B", "project_id": proj["id"], "tags": ["test"]},
        )
        self.assertEqual(st, 201)
        st, _, _ = self.srv.patch(f"/api/tasks/{t_done['id']}", {"done": True})
        self.assertEqual(st, 200)

        st, _, sess1 = self.srv.post(
            "/api/sessions",
            {
                "mode": "focus",
                "duration_minutes": 50,
                "session_date": "2026-12-04",
                "completed_at": "2026-12-04T16:00:00",
                "task_id": t_open["id"],
                "notes": "Lưu bền vững",
            },
        )
        self.assertEqual(st, 201)

        old_base_url = self.srv.base_url

        # 3. Stop server completely and start a brand new server on the SAME SQLite file
        self.srv.restart()
        self.assertNotEqual(self.srv.base_url, "")
        # Confirm it's a fresh server instance
        st, _, health = self.srv.get("/api/health")
        self.assertEqual(st, 200)
        self.assertEqual(health["status"], "ok")

        # 4. Verify all persisted state across restart
        st, _, settings = self.srv.get("/api/settings")
        self.assertEqual(st, 200)
        self.assertEqual(settings["focus_minutes"], 50)
        self.assertEqual(settings["short_minutes"], 10)
        self.assertEqual(settings["long_minutes"], 20)
        self.assertIs(settings["sound_enabled"], False)
        self.assertEqual(settings["theme"], "dark")

        st, _, projects = self.srv.get("/api/projects")
        self.assertEqual(st, 200)
        self.assertEqual(len(projects["projects"]), 1)
        self.assertEqual(projects["projects"][0]["name"], "Dự án Alpha")
        self.assertEqual(projects["projects"][0]["color"], "#4a7c9b")

        st, _, tags = self.srv.get("/api/tags")
        self.assertEqual(st, 200)
        self.assertEqual({t["name"] for t in tags["tags"]}, {"api", "quan-trọng", "test"})

        st, _, tasks = self.srv.get("/api/tasks")
        self.assertEqual(st, 200)
        by_title = {t["title"]: t for t in tasks["tasks"]}
        self.assertEqual(set(by_title.keys()), {"Tính năng A", "Tính năng B"})
        self.assertIs(by_title["Tính năng A"]["done"], False)
        self.assertEqual(by_title["Tính năng A"]["completed_pomodoros"], 1)
        self.assertIs(by_title["Tính năng B"]["done"], True)
        self.assertIsNotNone(by_title["Tính năng B"]["completed_at"])

        st, _, sessions = self.srv.get("/api/sessions")
        self.assertEqual(st, 200)
        self.assertEqual(len(sessions["sessions"]), 1)
        persisted_s = sessions["sessions"][0]
        self.assertEqual(persisted_s["id"], sess1["id"])
        self.assertEqual(persisted_s["duration_minutes"], 50)
        self.assertEqual(persisted_s["project_name"], "Dự án Alpha")
        self.assertEqual(set(persisted_s["tags"]), {"api", "quan-trọng"})
        self.assertEqual(persisted_s["notes"], "Lưu bền vững")

        st, _, analytics = self.srv.get("/api/analytics?period=week&date=2026-12-05")
        self.assertEqual(st, 200)
        self.assertEqual(analytics["total_sessions"], 1)
        self.assertEqual(analytics["total_focus_minutes"], 50)
        _ = old_base_url  # referenced for clarity

    def test_snapshot_integrity_after_task_and_project_mutation_or_deletion(self) -> None:
        st, _, proj_orig = self.srv.post(
            "/api/projects", {"name": "Dự án Gốc", "color": "#3d8b68"}
        )
        self.assertEqual(st, 201)

        st, _, proj_new = self.srv.post(
            "/api/projects", {"name": "Dự án Mới", "color": "#4a7c9b"}
        )
        self.assertEqual(st, 201)

        st, _, task = self.srv.post(
            "/api/tasks",
            {
                "title": "Công việc Gốc",
                "project_id": proj_orig["id"],
                "tags": ["snapshot-tag", "core"],
            },
        )
        self.assertEqual(st, 201)

        st, _, session = self.srv.post(
            "/api/sessions",
            {
                "mode": "focus",
                "duration_minutes": 25,
                "session_date": "2026-12-03",
                "completed_at": "2026-12-03T09:25:00",
                "task_id": task["id"],
            },
        )
        self.assertEqual(st, 201)

        # Mutate task title, project, and tags AFTER session was recorded
        st, _, _ = self.srv.patch(
            f"/api/tasks/{task['id']}",
            {
                "title": "Công việc Đã Đổi Tên",
                "project_id": proj_new["id"],
                "tags": ["other-tag"],
            },
        )
        self.assertEqual(st, 200)

        # Delete the task AND delete the original project
        st, _, _ = self.srv.delete(f"/api/tasks/{task['id']}")
        self.assertEqual(st, 200)
        st, _, _ = self.srv.delete(f"/api/projects/{proj_orig['id']}")
        self.assertEqual(st, 200)

        # Historical session MUST preserve original snapshots
        st, _, sessions_resp = self.srv.get("/api/sessions")
        self.assertEqual(st, 200)
        self.assertEqual(len(sessions_resp["sessions"]), 1)
        hist = sessions_resp["sessions"][0]
        self.assertEqual(hist["id"], session["id"])
        self.assertEqual(hist["task_title"], "Công việc Gốc")
        self.assertEqual(hist["project_name"], "Dự án Gốc")
        self.assertEqual(set(hist["tags"]), {"snapshot-tag", "core"})

        # Analytics MUST also preserve project_name_snapshot and session_tags
        st, _, analytics = self.srv.get("/api/analytics?period=week&date=2026-12-05")
        self.assertEqual(st, 200)
        self.assertEqual(analytics["total_sessions"], 1)
        self.assertEqual(analytics["total_focus_minutes"], 25)
        self.assertEqual(len(analytics["by_project"]), 1)
        self.assertEqual(analytics["by_project"][0]["project_name"], "Dự án Gốc")
        self.assertEqual(analytics["by_project"][0]["minutes"], 25)
        tag_names = {item["tag_name"] for item in analytics["by_tag"]}
        self.assertEqual(tag_names, {"snapshot-tag", "core"})


if __name__ == "__main__":
    unittest.main()
