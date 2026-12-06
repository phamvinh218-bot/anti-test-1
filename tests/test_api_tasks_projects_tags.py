"""Black-box acceptance tests for Health, Settings, Projects, Tags, Tasks, and Static/HTTP rules."""

from __future__ import annotations

import unittest

from tests.helpers import LiveTestServer


class TestApiTasksProjectsTags(unittest.TestCase):
    def setUp(self) -> None:
        self.srv = LiveTestServer().start()

    def tearDown(self) -> None:
        self.srv.cleanup()

    # ------------------------------------------------------------------
    # Health & Settings
    # ------------------------------------------------------------------
    def test_health_and_initial_empty_state(self) -> None:
        status, headers, body = self.srv.get("/api/health")
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers.get("content-type", ""))
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["service"], "podo-full")
        self.assertIs(body["db_ready"], True)

        for path, key in (
            ("/api/projects", "projects"),
            ("/api/tags", "tags"),
            ("/api/tasks", "tasks"),
            ("/api/sessions", "sessions"),
        ):
            st, _, data = self.srv.get(path)
            self.assertEqual(st, 200)
            self.assertEqual(data[key], [], f"Expected empty {key} on fresh DB")

    def test_settings_get_put_and_validation(self) -> None:
        status, _, settings = self.srv.get("/api/settings")
        self.assertEqual(status, 200)
        self.assertEqual(settings["focus_minutes"], 25)
        self.assertEqual(settings["short_minutes"], 5)
        self.assertEqual(settings["long_minutes"], 15)
        self.assertIs(settings["sound_enabled"], True)
        self.assertEqual(settings["theme"], "light")
        self.assertTrue(settings["updated_at"])

        # Partial update
        status, _, updated = self.srv.put(
            "/api/settings",
            {"focus_minutes": 45, "theme": "dark", "sound_enabled": False},
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["focus_minutes"], 45)
        self.assertEqual(updated["short_minutes"], 5)
        self.assertEqual(updated["long_minutes"], 15)
        self.assertIs(updated["sound_enabled"], False)
        self.assertEqual(updated["theme"], "dark")

        # Verify persisted on GET
        status, _, fetched = self.srv.get("/api/settings")
        self.assertEqual(status, 200)
        self.assertEqual(fetched["focus_minutes"], 45)
        self.assertEqual(fetched["theme"], "dark")
        self.assertIs(fetched["sound_enabled"], False)

        # Boundary & type rejections
        invalid_payloads = [
            {"focus_minutes": True},
            {"short_minutes": False},
            {"long_minutes": True},
            {"focus_minutes": 0},
            {"focus_minutes": 181},
            {"short_minutes": 0},
            {"short_minutes": 181},
            {"long_minutes": -5},
            {"long_minutes": 181},
            {"focus_minutes": "25"},
            {"theme": "sepia"},
            {"theme": 123},
            {"sound_enabled": 1},
            {"sound_enabled": "true"},
        ]
        for payload in invalid_payloads:
            st, _, err = self.srv.put("/api/settings", payload)
            self.assertEqual(st, 400, f"Expected 400 for payload {payload}, got {st}: {err}")
            self.assertIn("error", err)

        # Settings remained unchanged after invalid PUTs
        status, _, after = self.srv.get("/api/settings")
        self.assertEqual(status, 200)
        self.assertEqual(after["focus_minutes"], 45)
        self.assertEqual(after["theme"], "dark")
        self.assertIs(after["sound_enabled"], False)

    # ------------------------------------------------------------------
    # Projects & Tags CRUD
    # ------------------------------------------------------------------
    def test_projects_crud_and_validation(self) -> None:
        status, _, proj1 = self.srv.post("/api/projects", {"name": "Học Python"})
        self.assertEqual(status, 201)
        self.assertEqual(proj1["name"], "Học Python")
        self.assertEqual(proj1["color"], "#d95d39")
        self.assertIn("id", proj1)

        status, _, proj2 = self.srv.post(
            "/api/projects", {"name": "  Nghiên cứu  ", "color": "#3d8b68"}
        )
        self.assertEqual(status, 201)
        self.assertEqual(proj2["name"], "Nghiên cứu")
        self.assertEqual(proj2["color"], "#3d8b68")

        # Duplicate NOCASE -> 409
        status, _, err = self.srv.post("/api/projects", {"name": "học python"})
        self.assertEqual(status, 409)
        self.assertIn("error", err)

        # Invalid name / color -> 400
        for bad in (
            {},
            {"name": ""},
            {"name": "   "},
            {"name": "A" * 81},
            {"name": "Hợp lệ", "color": "red"},
            {"name": "Hợp lệ", "color": "#12345"},
            {"name": "Hợp lệ", "color": "#GGGGGG"},
        ):
            st, _, e = self.srv.post("/api/projects", bad)
            self.assertEqual(st, 400, f"Expected 400 for {bad}, got {st}: {e}")
            self.assertIn("error", e)

        # List projects
        status, _, listing = self.srv.get("/api/projects")
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["projects"]), 2)

        # Delete existing project
        status, _, deleted = self.srv.delete(f"/api/projects/{proj1['id']}")
        self.assertEqual(status, 200)
        self.assertIs(deleted["deleted"], True)
        self.assertEqual(deleted["id"], proj1["id"])

        # Delete nonexistent project -> 404
        status, _, err = self.srv.delete(f"/api/projects/{proj1['id']}")
        self.assertEqual(status, 404)
        self.assertIn("error", err)

    def test_tags_crud_and_validation(self) -> None:
        status, _, tag1 = self.srv.post("/api/tags", {"name": "Backend"})
        self.assertEqual(status, 201)
        self.assertEqual(tag1["name"], "Backend")

        # Duplicate NOCASE -> 409
        status, _, err = self.srv.post("/api/tags", {"name": "backend"})
        self.assertEqual(status, 409)
        self.assertIn("error", err)

        # Invalid tag names -> 400
        for bad in ({}, {"name": ""}, {"name": "   "}, {"name": "x" * 41}):
            st, _, e = self.srv.post("/api/tags", bad)
            self.assertEqual(st, 400, f"Expected 400 for {bad}, got {st}: {e}")

        status, _, listing = self.srv.get("/api/tags")
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["tags"]), 1)
        self.assertEqual(listing["tags"][0]["name"], "Backend")

        status, _, deleted = self.srv.delete(f"/api/tags/{tag1['id']}")
        self.assertEqual(status, 200)
        self.assertIs(deleted["deleted"], True)

        status, _, err = self.srv.delete(f"/api/tags/{tag1['id']}")
        self.assertEqual(status, 404)

    # ------------------------------------------------------------------
    # Tasks CRUD, auto-upsert, canonical tags, filtering, bulk delete
    # ------------------------------------------------------------------
    def test_tasks_crud_filters_and_canonical_tags(self) -> None:
        # Seed canonical tag "Backend"
        st, _, _ = self.srv.post("/api/tags", {"name": "Backend"})
        self.assertEqual(st, 201)

        # Create task with project_name auto-upsert and mixed-case + duplicate tags
        st, _, t1 = self.srv.post(
            "/api/tasks",
            {
                "title": "Xây dựng API báo cáo",
                "project_name": "PODO-full",
                "tags": ["backend", "BACKEND", "sqlite", "  ", "SQLite"],
                "estimated_pomodoros": 3,
            },
        )
        self.assertEqual(st, 201)
        self.assertEqual(t1["title"], "Xây dựng API báo cáo")
        self.assertIs(t1["done"], False)
        self.assertIsNone(t1["completed_at"])
        self.assertEqual(t1["estimated_pomodoros"], 3)
        self.assertEqual(t1["completed_pomodoros"], 0)
        self.assertIsNotNone(t1["project"])
        self.assertEqual(t1["project"]["name"], "PODO-full")
        # Canonical casing preserved for existing "Backend", deduplicated within request
        self.assertEqual(len(t1["tags"]), 2)
        self.assertIn("Backend", t1["tags"])
        self.assertEqual({tag.lower() for tag in t1["tags"]}, {"backend", "sqlite"})

        # Create second task reusing same project (different case) -> same project id
        st, _, t2 = self.srv.post(
            "/api/tasks",
            {
                "title": "Viết tài liệu",
                "project_name": "podo-full",
                "tags": ["docs"],
                "estimated_pomodoros": 1,
            },
        )
        self.assertEqual(st, 201)
        self.assertEqual(t2["project"]["id"], t1["project"]["id"])

        # Create third task with another project
        st, _, t3 = self.srv.post(
            "/api/tasks",
            {"title": "Đọc sách", "project_name": "Cá nhân"},
        )
        self.assertEqual(st, 201)
        self.assertEqual(t3["estimated_pomodoros"], 1)

        # Invalid task payloads -> 400 / 404
        for bad in (
            {"title": ""},
            {"title": "   "},
            {"title": "Hợp lệ", "estimated_pomodoros": True},
            {"title": "Hợp lệ", "estimated_pomodoros": 0},
            {"title": "Hợp lệ", "estimated_pomodoros": 51},
        ):
            s, _, e = self.srv.post("/api/tasks", bad)
            self.assertEqual(s, 400, f"Expected 400 for {bad}, got {s}: {e}")

        s, _, e = self.srv.post("/api/tasks", {"title": "Bad proj", "project_id": 99999})
        self.assertEqual(s, 404)
        self.assertIn("error", e)

        # PATCH done=True -> sets completed_at; done=False -> clears completed_at
        st, _, patched = self.srv.patch(f"/api/tasks/{t2['id']}", {"done": True})
        self.assertEqual(st, 200)
        self.assertIs(patched["done"], True)
        self.assertIsNotNone(patched["completed_at"])

        st, _, patched_back = self.srv.patch(f"/api/tasks/{t2['id']}", {"done": False})
        self.assertEqual(st, 200)
        self.assertIs(patched_back["done"], False)
        self.assertIsNone(patched_back["completed_at"])

        # Mark t2 done again for filtering & bulk delete tests
        st, _, _ = self.srv.patch(f"/api/tasks/{t2['id']}", {"done": True})
        self.assertEqual(st, 200)

        # PATCH with nonexistent project_id -> 404 (never 500)
        st, _, err = self.srv.patch(f"/api/tasks/{t1['id']}", {"project_id": 999999})
        self.assertEqual(st, 404)
        self.assertIn("error", err)

        # Filter by done=true / done=false / project_id / tag
        st, _, done_tasks = self.srv.get("/api/tasks?done=true")
        self.assertEqual(st, 200)
        self.assertEqual([t["id"] for t in done_tasks["tasks"]], [t2["id"]])

        st, _, open_tasks = self.srv.get("/api/tasks?done=false")
        self.assertEqual(st, 200)
        self.assertEqual({t["id"] for t in open_tasks["tasks"]}, {t1["id"], t3["id"]})

        st, _, proj_tasks = self.srv.get(f"/api/tasks?project_id={t1['project']['id']}")
        self.assertEqual(st, 200)
        self.assertEqual({t["id"] for t in proj_tasks["tasks"]}, {t1["id"], t2["id"]})

        st, _, tag_tasks = self.srv.get("/api/tasks?tag=backend")
        self.assertEqual(st, 200)
        self.assertEqual([t["id"] for t in tag_tasks["tasks"]], [t1["id"]])

        # DELETE /api/tasks without ?done=true -> MUST return 400
        st, _, err = self.srv.delete("/api/tasks")
        self.assertEqual(st, 400)
        self.assertIn("error", err)

        st, _, err = self.srv.delete("/api/tasks?done=false")
        self.assertEqual(st, 400)
        self.assertIn("error", err)

        # DELETE /api/tasks?done=true -> deletes only completed tasks
        st, _, bulk = self.srv.delete("/api/tasks?done=true")
        self.assertEqual(st, 200)
        self.assertEqual(bulk["deleted_count"], 1)

        st, _, remaining = self.srv.get("/api/tasks")
        self.assertEqual(st, 200)
        self.assertEqual({t["id"] for t in remaining["tasks"]}, {t1["id"], t3["id"]})

        # Single DELETE /api/tasks/<id>
        st, _, deleted = self.srv.delete(f"/api/tasks/{t3['id']}")
        self.assertEqual(st, 200)
        self.assertIs(deleted["deleted"], True)

        st, _, err = self.srv.delete(f"/api/tasks/{t3['id']}")
        self.assertEqual(st, 404)

    # ------------------------------------------------------------------
    # Static UI & HTTP protocol safety checks
    # ------------------------------------------------------------------
    def test_static_ui_and_http_error_contracts(self) -> None:
        st, headers, html_text = self.srv.get("/")
        self.assertEqual(st, 200)
        self.assertIn("text/html", headers.get("content-type", ""))
        self.assertIn("Đồng hồ &amp; Công việc" if "Đồng hồ &amp; Công việc" in html_text else "Đồng hồ & Công việc", html_text)
        self.assertIn("Báo cáo phân tích", html_text)

        st, headers, css_text = self.srv.get("/styles.css")
        self.assertEqual(st, 200)
        self.assertIn("text/css", headers.get("content-type", ""))
        self.assertIn("--bg", css_text)

        st, headers, js_text = self.srv.get("/app.js")
        self.assertEqual(st, 200)
        self.assertIn("javascript", headers.get("content-type", ""))
        self.assertTrue(len(js_text) > 100)

        # Path traversal rejection
        for bad_path in ("/../app.py", "/%2e%2e/app.py", "/..%2fapp.py"):
            st, _, _ = self.srv.get(bad_path)
            self.assertIn(st, (403, 404), f"Traversal {bad_path} returned {st}")

        # Unknown API route -> JSON 404
        st, headers, err = self.srv.get("/api/unknown")
        self.assertEqual(st, 404)
        self.assertIn("application/json", headers.get("content-type", ""))
        self.assertIn("error", err)

        # Unsupported HTTP method -> JSON 405
        st, headers, err = self.srv.put("/api/health", {})
        self.assertEqual(st, 405)
        self.assertIn("application/json", headers.get("content-type", ""))
        self.assertIn("error", err)

        # Non-dict JSON body -> JSON 400
        for non_dict in (["a"], "string", 42):
            st, headers, err = self.srv.post("/api/projects", non_dict)
            self.assertEqual(st, 400)
            self.assertIn("application/json", headers.get("content-type", ""))
            self.assertIn("error", err)

        # Invalid JSON body -> JSON 400
        st, headers, err = self.srv.raw_request(
            "POST",
            "/api/projects",
            raw_body=b"{not valid json",
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(st, 400)
        self.assertIn("application/json", headers.get("content-type", ""))
        self.assertIn("error", err)


if __name__ == "__main__":
    unittest.main()
