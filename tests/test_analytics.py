"""Black-box acceptance tests verifying weekly/monthly Analytics directly against SQLite."""

from __future__ import annotations

import calendar
import datetime as dt
import sqlite3
import unittest
from typing import Any, Dict, List, Tuple

from tests.helpers import LiveTestServer


def compute_independent_analytics_from_sqlite(
    db_path: str,
    start_date: str,
    end_date: str,
    prev_start_date: str,
    prev_end_date: str,
) -> Dict[str, Any]:
    """Independently compute analytics directly via raw sqlite3 SQL queries."""
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()

        total_sessions, total_minutes = cur.execute(
            """
            SELECT COUNT(*), COALESCE(SUM(duration_minutes), 0)
            FROM focus_sessions
            WHERE mode = 'focus' AND session_date BETWEEN ? AND ?
            """,
            (start_date, end_date),
        ).fetchone()

        day_rows = cur.execute(
            """
            SELECT session_date, COUNT(*), COALESCE(SUM(duration_minutes), 0)
            FROM focus_sessions
            WHERE mode = 'focus' AND session_date BETWEEN ? AND ?
            GROUP BY session_date
            """,
            (start_date, end_date),
        ).fetchall()
        by_day_map: Dict[str, Tuple[int, int]] = {r[0]: (r[1], r[2]) for r in day_rows}

        proj_rows = cur.execute(
            """
            SELECT project_id, project_name_snapshot, COUNT(*), COALESCE(SUM(duration_minutes), 0)
            FROM focus_sessions
            WHERE mode = 'focus' AND session_date BETWEEN ? AND ?
            GROUP BY project_id, project_name_snapshot
            ORDER BY 4 DESC, 3 DESC, 2 ASC
            """,
            (start_date, end_date),
        ).fetchall()

        tag_rows = cur.execute(
            """
            SELECT st.tag_name, COUNT(*), COALESCE(SUM(fs.duration_minutes), 0)
            FROM focus_sessions fs
            JOIN session_tags st ON st.session_id = fs.id
            WHERE fs.mode = 'focus' AND fs.session_date BETWEEN ? AND ?
            GROUP BY st.tag_name
            ORDER BY 3 DESC, 2 DESC, 1 ASC
            """,
            (start_date, end_date),
        ).fetchall()

        untagged_sessions, untagged_minutes = cur.execute(
            """
            SELECT COUNT(*), COALESCE(SUM(fs.duration_minutes), 0)
            FROM focus_sessions fs
            WHERE fs.mode = 'focus'
              AND fs.session_date BETWEEN ? AND ?
              AND NOT EXISTS (
                  SELECT 1 FROM session_tags st WHERE st.session_id = fs.id
              )
            """,
            (start_date, end_date),
        ).fetchone()

        prev_sessions, prev_minutes = cur.execute(
            """
            SELECT COUNT(*), COALESCE(SUM(duration_minutes), 0)
            FROM focus_sessions
            WHERE mode = 'focus' AND session_date BETWEEN ? AND ?
            """,
            (prev_start_date, prev_end_date),
        ).fetchone()
    finally:
        conn.close()

    start_d = dt.date.fromisoformat(start_date)
    end_d = dt.date.fromisoformat(end_date)
    days_count = (end_d - start_d).days + 1
    today = dt.date.today()

    daily_series: List[Dict[str, Any]] = []
    for offset in range(days_count):
        cur_d = start_d + dt.timedelta(days=offset)
        iso = cur_d.isoformat()
        sess, mins = by_day_map.get(iso, (0, 0))
        daily_series.append(
            {
                "date": iso,
                "sessions": sess,
                "minutes": mins,
                "hours": round(mins / 60.0, 2),
                "is_today": cur_d == today,
            }
        )

    active_days = sum(1 for d in daily_series if d["sessions"] > 0)
    best_day = (
        max(
            (d for d in daily_series if d["sessions"] > 0),
            key=lambda d: (d["sessions"], d["minutes"], d["date"]),
        )
        if total_sessions > 0
        else None
    )

    by_project = [
        {
            "project_id": pid,
            "project_name": pname,
            "sessions": psess,
            "minutes": pmins,
            "hours": round(pmins / 60.0, 2),
            "percentage": round((pmins / total_minutes) * 100.0, 1) if total_minutes > 0 else 0.0,
        }
        for pid, pname, psess, pmins in proj_rows
    ]

    by_tag = [
        {
            "tag_name": tname,
            "sessions": tsess,
            "minutes": tmins,
            "hours": round(tmins / 60.0, 2),
            "percentage": round((tmins / total_minutes) * 100.0, 1) if total_minutes > 0 else 0.0,
        }
        for tname, tsess, tmins in tag_rows
    ]

    # Trend computation per SPEC 5.6
    eval_days = list(daily_series)
    excluded_today = False
    if len(eval_days) >= 3 and eval_days[-1]["is_today"] and eval_days[-1]["sessions"] == 0:
        eval_days = eval_days[:-1]
        excluded_today = True

    mid = len(eval_days) // 2
    first_half = eval_days[:mid]
    second_half = eval_days[mid:]
    avg_first = sum(d["sessions"] for d in first_half) / len(first_half)
    avg_second = sum(d["sessions"] for d in second_half) / len(second_half)

    if avg_first == 0 and avg_second == 0:
        tone = "neutral"
        delta_pct = 0.0
    else:
        delta_pct = 100.0 if avg_first == 0 else ((avg_second - avg_first) / avg_first) * 100.0
        if delta_pct >= 12.0:
            tone = "up"
        elif delta_pct <= -12.0:
            tone = "down"
        else:
            tone = "steady"

    if prev_sessions == 0:
        prev_delta_pct = 100.0 if total_sessions > 0 else 0.0
    else:
        prev_delta_pct = round(((total_sessions - prev_sessions) / prev_sessions) * 100.0, 1)

    return {
        "total_sessions": total_sessions,
        "total_focus_minutes": total_minutes,
        "total_focus_hours": round(total_minutes / 60.0, 2),
        "days_count": days_count,
        "active_days": active_days,
        "avg_sessions_per_day": round(total_sessions / days_count, 2),
        "avg_sessions_per_active_day": round(total_sessions / active_days, 2) if active_days > 0 else 0.0,
        "best_day": best_day,
        "daily_series": daily_series,
        "by_project": by_project,
        "by_tag": by_tag,
        "untagged_sessions": untagged_sessions,
        "untagged_minutes": untagged_minutes,
        "trend": {
            "tone": tone,
            "delta_pct": delta_pct,
            "excluded_in_progress_today": excluded_today,
        },
        "previous_period": {
            "start_date": prev_start_date,
            "end_date": prev_end_date,
            "total_sessions": prev_sessions,
            "total_focus_minutes": prev_minutes,
            "delta_sessions": total_sessions - prev_sessions,
            "delta_minutes": total_minutes - prev_minutes,
            "delta_pct": prev_delta_pct,
        },
    }


class TestAnalytics(unittest.TestCase):
    def setUp(self) -> None:
        self.srv = LiveTestServer().start()

    def tearDown(self) -> None:
        self.srv.cleanup()

    def _post_session(
        self,
        session_date: str,
        duration_minutes: int = 25,
        mode: str = "focus",
        project_name: str | None = None,
        tags: List[str] | None = None,
        hour: int = 10,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "mode": mode,
            "duration_minutes": duration_minutes,
            "session_date": session_date,
            "completed_at": f"{session_date}T{hour:02d}:25:00",
        }
        if project_name is not None:
            payload["project_name"] = project_name
        if tags is not None:
            payload["tags"] = tags
        st, _, data = self.srv.post("/api/sessions", payload)
        self.assertEqual(st, 201, f"Failed creating session {payload}: {data}")
        return data

    def test_empty_database_analytics_has_no_sample_data(self) -> None:
        for endpoint in (
            "/api/analytics?period=week",
            "/api/analytics?period=month",
            "/api/analytics/weekly",
            "/api/analytics/monthly",
        ):
            st, _, data = self.srv.get(endpoint)
            self.assertEqual(st, 200, f"{endpoint} returned {st}: {data}")
            self.assertEqual(data["total_sessions"], 0)
            self.assertEqual(data["total_focus_minutes"], 0)
            self.assertEqual(data["total_focus_hours"], 0)
            self.assertEqual(data["active_days"], 0)
            self.assertIsNone(data["best_day"])
            self.assertEqual(data["trend"]["tone"], "neutral")
            self.assertEqual(data["by_project"], [])
            self.assertEqual(data["by_tag"], [])
            self.assertEqual(data["recent_sessions"], [])
            self.assertEqual(len(data["recommendations"]), 3)

    def test_weekly_analytics_matches_independent_sqlite_queries(self) -> None:
        # Target rolling week for date=2026-12-05 is 2026-11-29 .. 2026-12-05
        # Previous week is 2026-11-22 .. 2026-11-28
        # In-window focus sessions
        self._post_session("2026-11-29", 25, "focus", "PODO-full", ["backend", "sqlite"])
        self._post_session("2026-12-01", 50, "focus", "PODO-full", ["backend", "api"])
        self._post_session("2026-12-02", 25, "focus", "Học Python", ["reading"])
        self._post_session("2026-12-04", 30, "focus", "PODO-full", ["frontend"])
        self._post_session("2026-12-04", 30, "focus", "PODO-full", ["backend"])
        # Uncategorized & untagged focus session on 2026-12-05
        self._post_session("2026-12-05", 40, "focus", None, [])

        # Noise: break sessions inside window (MUST be excluded from focus analytics)
        self._post_session("2026-12-04", 5, "short", "PODO-full", ["backend"])
        self._post_session("2026-12-05", 15, "long", "Học Python", ["reading"])

        # Previous period focus sessions (2026-11-22 .. 2026-11-28)
        self._post_session("2026-11-25", 25, "focus", "PODO-full", ["backend"])
        self._post_session("2026-11-28", 25, "focus", "PODO-full", ["sqlite"])

        # Future out-of-window session
        self._post_session("2026-12-06", 60, "focus", "PODO-full", ["backend"])

        st, _, api = self.srv.get("/api/analytics?period=week&date=2026-12-05")
        self.assertEqual(st, 200)

        expected = compute_independent_analytics_from_sqlite(
            str(self.srv.db_path),
            start_date="2026-11-29",
            end_date="2026-12-05",
            prev_start_date="2026-11-22",
            prev_end_date="2026-11-28",
        )

        self.assertEqual(api["total_sessions"], expected["total_sessions"])
        self.assertEqual(api["total_focus_minutes"], expected["total_focus_minutes"])
        self.assertAlmostEqual(api["total_focus_hours"], expected["total_focus_hours"], places=2)
        self.assertEqual(api["days_count"], 7)
        self.assertEqual(api["active_days"], expected["active_days"])
        self.assertAlmostEqual(api["avg_sessions_per_day"], expected["avg_sessions_per_day"], places=2)
        self.assertAlmostEqual(
            api["avg_sessions_per_active_day"], expected["avg_sessions_per_active_day"], places=2
        )

        # Best day check (2026-12-04 has 2 sessions, 60 mins)
        self.assertIsNotNone(api["best_day"])
        self.assertEqual(api["best_day"]["date"], expected["best_day"]["date"])
        self.assertEqual(api["best_day"]["sessions"], expected["best_day"]["sessions"])
        self.assertEqual(api["best_day"]["minutes"], expected["best_day"]["minutes"])

        # Daily series exact check
        self.assertEqual(len(api["daily_series"]), 7)
        for got_d, exp_d in zip(api["daily_series"], expected["daily_series"]):
            self.assertEqual(got_d["date"], exp_d["date"])
            self.assertEqual(got_d["sessions"], exp_d["sessions"])
            self.assertEqual(got_d["minutes"], exp_d["minutes"])
            self.assertAlmostEqual(got_d["hours"], exp_d["hours"], places=2)
            self.assertIn("weekday", got_d)
            self.assertIn("short_weekday", got_d)

        # by_project exact check (including 'Không phân loại')
        self.assertEqual(len(api["by_project"]), len(expected["by_project"]))
        for got_p, exp_p in zip(api["by_project"], expected["by_project"]):
            self.assertEqual(got_p["project_id"], exp_p["project_id"])
            self.assertEqual(got_p["project_name"], exp_p["project_name"])
            self.assertEqual(got_p["sessions"], exp_p["sessions"])
            self.assertEqual(got_p["minutes"], exp_p["minutes"])
            self.assertAlmostEqual(got_p["hours"], exp_p["hours"], places=2)
            self.assertAlmostEqual(got_p["percentage"], exp_p["percentage"], places=1)

        # by_tag exact check
        self.assertEqual(len(api["by_tag"]), len(expected["by_tag"]))
        for got_t, exp_t in zip(api["by_tag"], expected["by_tag"]):
            self.assertEqual(got_t["tag_name"], exp_t["tag_name"])
            self.assertEqual(got_t["sessions"], exp_t["sessions"])
            self.assertEqual(got_t["minutes"], exp_t["minutes"])
            self.assertAlmostEqual(got_t["hours"], exp_t["hours"], places=2)
            self.assertAlmostEqual(got_t["percentage"], exp_t["percentage"], places=1)
        self.assertEqual(api["untagged_sessions"], expected["untagged_sessions"])
        self.assertEqual(api["untagged_minutes"], expected["untagged_minutes"])

        # Previous period & trend
        self.assertEqual(api["trend"]["tone"], expected["trend"]["tone"])
        self.assertEqual(
            api["previous_period"]["total_sessions"], expected["previous_period"]["total_sessions"]
        )
        self.assertEqual(
            api["previous_period"]["total_focus_minutes"],
            expected["previous_period"]["total_focus_minutes"],
        )
        self.assertEqual(
            api["previous_period"]["delta_sessions"], expected["previous_period"]["delta_sessions"]
        )
        self.assertEqual(
            api["previous_period"]["delta_minutes"], expected["previous_period"]["delta_minutes"]
        )
        self.assertEqual(len(api["recommendations"]), 3)

        # Also check range=calendar for 2026-12-05 (Saturday -> Mon 2026-11-30 .. Sun 2026-12-06)
        st, _, cal_week = self.srv.get("/api/analytics?period=week&date=2026-12-05&range=calendar")
        self.assertEqual(st, 200)
        self.assertEqual(cal_week["daily_series"][0]["date"], "2026-11-30")
        self.assertEqual(cal_week["daily_series"][-1]["date"], "2026-12-06")
        # Excludes 2026-11-29 (25m), includes 2026-12-06 (60m)
        self.assertEqual(cal_week["total_sessions"], 6)
        self.assertEqual(cal_week["total_focus_minutes"], 235)

    def test_monthly_analytics_boundaries_and_sqlite_verification(self) -> None:
        # Target calendar month: December 2026 (2026-12-01 .. 2026-12-31, 31 days)
        # Previous calendar month: November 2026 (2026-11-01 .. 2026-11-30)
        # Boundary days inside Dec 2026
        self._post_session("2026-12-01", 25, "focus", "Dự án Tháng 12", ["planning"])
        self._post_session("2026-12-10", 45, "focus", "Dự án Tháng 12", ["deep-work", "coding"])
        self._post_session("2026-12-10", 45, "focus", "Dự án Tháng 12", ["coding"])
        self._post_session("2026-12-20", 30, "focus", "Đọc sách", ["learning"])
        self._post_session("2026-12-31", 25, "focus", "Dự án Tháng 12", ["review"])

        # Break noise in Dec 2026
        self._post_session("2026-12-10", 10, "short", "Dự án Tháng 12", ["coding"])

        # Boundary sessions OUTSIDE Dec 2026 (Nov 2026 & Jan 2027)
        self._post_session("2026-11-01", 25, "focus", "Dự án Tháng 11", ["nov"])
        self._post_session("2026-11-30", 50, "focus", "Dự án Tháng 11", ["nov"])
        self._post_session("2027-01-01", 60, "focus", "Dự án Tháng 1", ["jan"])

        st, _, api = self.srv.get("/api/analytics?period=month&date=2026-12-05")
        self.assertEqual(st, 200)

        expected = compute_independent_analytics_from_sqlite(
            str(self.srv.db_path),
            start_date="2026-12-01",
            end_date="2026-12-31",
            prev_start_date="2026-11-01",
            prev_end_date="2026-11-30",
        )

        _, days_in_dec = calendar.monthrange(2026, 12)
        self.assertEqual(days_in_dec, 31)
        self.assertEqual(api["days_count"], 31)
        self.assertEqual(len(api["daily_series"]), 31)
        self.assertEqual(api["daily_series"][0]["date"], "2026-12-01")
        self.assertEqual(api["daily_series"][-1]["date"], "2026-12-31")

        self.assertEqual(api["total_sessions"], expected["total_sessions"])
        self.assertEqual(api["total_focus_minutes"], expected["total_focus_minutes"])
        self.assertAlmostEqual(api["total_focus_hours"], expected["total_focus_hours"], places=2)
        self.assertEqual(api["best_day"]["date"], "2026-12-10")
        self.assertEqual(api["best_day"]["sessions"], 2)
        self.assertEqual(api["best_day"]["minutes"], 90)

        # Nov & Jan must NOT appear in Dec by_project / by_tag
        proj_names = [p["project_name"] for p in api["by_project"]]
        self.assertEqual(proj_names, ["Dự án Tháng 12", "Đọc sách"])
        for got_p, exp_p in zip(api["by_project"], expected["by_project"]):
            self.assertEqual(got_p["minutes"], exp_p["minutes"])
            self.assertAlmostEqual(got_p["percentage"], exp_p["percentage"], places=1)

        for got_t, exp_t in zip(api["by_tag"], expected["by_tag"]):
            self.assertEqual(got_t["tag_name"], exp_t["tag_name"])
            self.assertEqual(got_t["minutes"], exp_t["minutes"])
            self.assertAlmostEqual(got_t["percentage"], exp_t["percentage"], places=1)

        # Previous period must match full November 2026 (2 sessions, 75 minutes)
        self.assertEqual(api["previous_period"]["start_date"], "2026-11-01")
        self.assertEqual(api["previous_period"]["end_date"], "2026-11-30")
        self.assertEqual(api["previous_period"]["total_sessions"], 2)
        self.assertEqual(api["previous_period"]["total_focus_minutes"], 75)
        self.assertEqual(api["previous_period"]["delta_sessions"], 3)
        self.assertEqual(api["previous_period"]["delta_minutes"], 95)

    def test_trend_classifications_and_invalid_query_params(self) -> None:
        # 1. Steady trend (past week 2025-10-01..2025-10-07: first 3 days = 3 sessions, last 4 days = 4 sessions -> avg 1.0 vs 1.0)
        for d in ("2025-10-01", "2025-10-02", "2025-10-03", "2025-10-04", "2025-10-05", "2025-10-06", "2025-10-07"):
            self._post_session(d, 25)
        st, _, steady_res = self.srv.get("/api/analytics?period=week&date=2025-10-07")
        self.assertEqual(st, 200)
        self.assertEqual(steady_res["trend"]["tone"], "steady")
        self.assertEqual(steady_res["trend"]["label"], "Ổn định đều đặn")

        # 2. Upward trend (past week 2025-11-01..2025-11-07: first half low, second half high)
        self._post_session("2025-11-01", 25)
        for d in ("2025-11-05", "2025-11-06", "2025-11-07"):
            self._post_session(d, 25)
            self._post_session(d, 25)
        st, _, up_res = self.srv.get("/api/analytics?period=week&date=2025-11-07")
        self.assertEqual(st, 200)
        self.assertEqual(up_res["trend"]["tone"], "up")
        self.assertEqual(up_res["trend"]["label"], "Tăng tích cực")
        self.assertTrue(up_res["trend"]["badge"].startswith("+"))

        # 3. Downward trend (past week 2025-12-01..2025-12-07: first half high, second half 0)
        for d in ("2025-12-01", "2025-12-02", "2025-12-03"):
            self._post_session(d, 25)
            self._post_session(d, 25)
        st, _, down_res = self.srv.get("/api/analytics?period=week&date=2025-12-07")
        self.assertEqual(st, 200)
        self.assertEqual(down_res["trend"]["tone"], "down")
        self.assertEqual(down_res["trend"]["label"], "Có dấu hiệu giảm")

        # 4. Excluded in-progress today check (using dynamic dt.date.today() with 0 sessions today)
        today = dt.date.today()
        yesterday = (today - dt.timedelta(days=1)).isoformat()
        two_days_ago = (today - dt.timedelta(days=2)).isoformat()
        self._post_session(two_days_ago, 25)
        self._post_session(yesterday, 25)
        st, _, today_res = self.srv.get(f"/api/analytics?period=week&date={today.isoformat()}")
        self.assertEqual(st, 200)
        self.assertIs(today_res["trend"]["excluded_in_progress_today"], True)

        # 5. Invalid analytics params -> 400
        for bad_url in (
            "/api/analytics?date=2026-02-30",
            "/api/analytics?period=year",
            "/api/analytics?range=quarterly",
        ):
            st, _, err = self.srv.get(bad_url)
            self.assertEqual(st, 400, f"Expected 400 for {bad_url}, got {st}: {err}")
            self.assertIn("error", err)


if __name__ == "__main__":
    unittest.main()
