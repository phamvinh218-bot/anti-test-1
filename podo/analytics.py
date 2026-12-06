"""Tổng hợp báo cáo năng suất theo tuần/tháng trực tiếp từ SQLite."""

from __future__ import annotations

import calendar
import math
from datetime import date, timedelta
from typing import Any

from .config import (
    SHORT_WEEKDAYS,
    UNCATEGORIZED_PROJECT_COLOR,
    UNCATEGORIZED_PROJECT_NAME,
    VIETNAMESE_WEEKDAYS,
)
from .db import Database
from .repository import ApiError, Repository, parse_iso_date


def _format_decimal_vi(value: float, decimals: int = 1) -> str:
    formatted = f"{value:.{decimals}f}"
    if decimals > 0:
        formatted = formatted.rstrip("0").rstrip(".")
    return formatted.replace(".", ",")


def _format_duration_vi(total_minutes: int) -> str:
    hours = total_minutes // 60
    mins = total_minutes % 60
    if hours == 0:
        return f"{mins} phút"
    if mins == 0:
        return f"{hours} giờ"
    return f"{hours} giờ {mins} phút"


def _resolve_date_window(
    *,
    period: str,
    ref_date: date,
    range_mode: str | None,
) -> tuple[str, date, date, date, date]:
    if period not in ("week", "month"):
        raise ApiError(
            400,
            "validation_error",
            "Tham số 'period' chỉ chấp nhận 'week' hoặc 'month'.",
        )
    if range_mode is not None and range_mode not in ("rolling", "calendar"):
        raise ApiError(
            400,
            "validation_error",
            "Tham số 'range' chỉ chấp nhận 'rolling' hoặc 'calendar'.",
        )

    effective_range = range_mode or ("rolling" if period == "week" else "calendar")

    if period == "week":
        if effective_range == "rolling":
            end_date = ref_date
            start_date = ref_date - timedelta(days=6)
        else:
            start_date = ref_date - timedelta(days=ref_date.weekday())
            end_date = start_date + timedelta(days=6)
    else:
        if effective_range == "calendar":
            start_date = ref_date.replace(day=1)
            last_day = calendar.monthrange(ref_date.year, ref_date.month)[1]
            end_date = ref_date.replace(day=last_day)
        else:
            end_date = ref_date
            start_date = ref_date - timedelta(days=29)

    days_count = (end_date - start_date).days + 1
    if period == "month" and effective_range == "calendar":
        prev_end = start_date - timedelta(days=1)
        prev_start = prev_end.replace(day=1)
    else:
        prev_end = start_date - timedelta(days=1)
        prev_start = prev_end - timedelta(days=days_count - 1)

    return effective_range, start_date, end_date, prev_start, prev_end


def _evaluate_trend(
    daily_series: list[dict[str, Any]],
    previous_period: dict[str, Any],
) -> dict[str, Any]:
    """Đánh giá xu hướng tập trung kế thừa logic từ analyze_productivity.py."""
    if not daily_series:
        return {
            "label": "Chưa có dữ liệu",
            "tone": "neutral",
            "badge": "Chưa đủ dữ liệu",
            "summary": "Chưa có bản ghi nào để đánh giá xu hướng.",
            "delta_pct": 0.0,
            "avg_first": 0.0,
            "avg_second": 0.0,
            "excluded_in_progress_today": False,
            "previous_period": previous_period,
        }

    excluded_today = False
    eval_days = list(daily_series)
    if len(eval_days) >= 3 and eval_days[-1]["is_today"] and eval_days[-1]["sessions"] == 0:
        eval_days = eval_days[:-1]
        excluded_today = True

    if sum(d["sessions"] for d in eval_days) == 0:
        return {
            "label": "Chưa có phiên tập trung",
            "tone": "neutral",
            "badge": "0 phiên",
            "summary": "Khoảng thời gian này chưa ghi nhận phiên tập trung nào hoàn thành.",
            "delta_pct": 0.0,
            "avg_first": 0.0,
            "avg_second": 0.0,
            "excluded_in_progress_today": excluded_today,
            "previous_period": previous_period,
        }

    if len(eval_days) < 2:
        return {
            "label": "Chưa đủ ngày so sánh",
            "tone": "neutral",
            "badge": "Cần thêm dữ liệu",
            "summary": "Cần ít nhất 2 ngày đã hoàn tất để đánh giá xu hướng năng suất.",
            "delta_pct": None,
            "avg_first": 0.0,
            "avg_second": 0.0,
            "excluded_in_progress_today": excluded_today,
            "previous_period": previous_period,
        }

    mid = len(eval_days) // 2
    first_half = eval_days[:mid]
    second_half = eval_days[mid:]

    avg_first = sum(d["sessions"] for d in first_half) / len(first_half)
    avg_second = sum(d["sessions"] for d in second_half) / len(second_half)

    if avg_first == 0 and avg_second > 0:
        delta_pct = 100.0
    elif avg_first == 0:
        delta_pct = 0.0
    else:
        delta_pct = ((avg_second - avg_first) / avg_first) * 100.0

    today_note = (
        f" (Chưa tính hôm nay {daily_series[-1]['label']} vì đang ở 0 phiên.)"
        if excluded_today
        else ""
    )

    rounded_int = int(round(delta_pct))
    if delta_pct >= 12.0:
        tone = "up"
        label = "Tăng tích cực"
        badge = f"+{rounded_int}%"
        summary = (
            f"Nhịp tập trung cải thiện rõ rệt: giai đoạn sau đạt trung bình "
            f"{_format_decimal_vi(avg_second)} phiên/ngày so với "
            f"{_format_decimal_vi(avg_first)} phiên/ngày ở giai đoạn đầu.{today_note}"
        )
    elif delta_pct <= -12.0:
        tone = "down"
        label = "Có dấu hiệu giảm"
        badge = f"{rounded_int}%"
        summary = (
            f"Số phiên giảm nhẹ gần đây: giai đoạn sau đạt trung bình "
            f"{_format_decimal_vi(avg_second)} phiên/ngày so với "
            f"{_format_decimal_vi(avg_first)} phiên/ngày trước đó.{today_note}"
        )
    else:
        tone = "steady"
        label = "Ổn định đều đặn"
        sign = "+" if delta_pct > 0.5 and rounded_int >= 0 else ""
        badge = f"{sign}{rounded_int}%"
        summary = (
            f"Phong độ duy trì cân bằng quanh mức {_format_decimal_vi(avg_second)} phiên/ngày "
            f"(giai đoạn đầu: {_format_decimal_vi(avg_first)} phiên/ngày).{today_note}"
        )

    return {
        "label": label,
        "tone": tone,
        "badge": badge,
        "summary": summary,
        "delta_pct": round(delta_pct, 1),
        "avg_first": round(avg_first, 2),
        "avg_second": round(avg_second, 2),
        "excluded_in_progress_today": excluded_today,
        "previous_period": previous_period,
    }


def _build_recommendations(
    *,
    daily_series: list[dict[str, Any]],
    best_day: dict[str, Any] | None,
    by_project: list[dict[str, Any]],
    trend: dict[str, Any],
    avg_sessions_per_active_day: float,
) -> list[dict[str, str]]:
    """Sinh đúng 3 gợi ý tiếng Việt cá nhân hóa theo dữ liệu thực tế."""
    # Gợi ý 1: Ngày năng suất cao nhất
    if best_day is not None and best_day["sessions"] > 0:
        rec1 = {
            "title": f"Dồn việc trọng tâm vào nhóm ngày mạnh như {best_day['weekday']}",
            "body": (
                f"Bạn đạt đỉnh {best_day['sessions']} phiên ({_format_duration_vi(best_day['minutes'])}) "
                f"vào {best_day['weekday']} ({best_day['label']}). Hãy khóa sẵn 2–3 khối giờ đầu ngày "
                f"cho các đầu việc đòi hỏi tư duy sâu và hạn chế lịch họp chen ngang."
            ),
        }
    else:
        rec1 = {
            "title": "Khóa khung giờ vàng cố định cho phiên đầu tiên",
            "body": (
                "Hãy chọn một khung giờ cố định vào buổi sáng (ví dụ 09:00–10:00) để hoàn thành "
                "ít nhất 2 phiên Pomodoro liên tiếp trước khi mở email hay tin nhắn."
            ),
        }

    # Gợi ý 2: Phân bổ dự án hoặc giữ đà ngày thấp điểm
    named_projects = [p for p in by_project if p["project_name"] != UNCATEGORIZED_PROJECT_NAME]
    uncategorized = next((p for p in by_project if p["project_name"] == UNCATEGORIZED_PROJECT_NAME), None)

    if uncategorized is not None and uncategorized["percentage"] >= 50.0:
        rec2 = {
            "title": "Gắn dự án cụ thể cho mỗi phiên để theo dõi phân bổ rõ hơn",
            "body": (
                f"Có {_format_decimal_vi(uncategorized['percentage'])}% thời gian tập trung chưa gắn dự án. "
                f"Hãy chọn sẵn một công việc hoặc dự án ở thẻ đồng hồ trước khi bấm Bắt đầu để báo cáo phản ánh sát mục tiêu."
            ),
        }
    elif named_projects:
        top_proj = named_projects[0]
        rec2 = {
            "title": f"Cân bằng thời lượng quanh dự án trọng tâm '{top_proj['project_name']}'",
            "body": (
                f"Dự án '{top_proj['project_name']}' đang chiếm {_format_decimal_vi(top_proj['percentage'])}% "
                f"tổng thời gian tập trung ({top_proj['sessions']} phiên · {_format_duration_vi(top_proj['minutes'])}). "
                f"Hãy rà soát lại danh sách việc còn tồn để phân bổ đều cho các đầu việc ưu tiên khác."
            ),
        }
    else:
        has_unstarted_today = bool(daily_series and daily_series[-1]["is_today"] and daily_series[-1]["sessions"] == 0)
        if has_unstarted_today:
            rec2 = {
                "title": "Tạo đà sớm bằng quy tắc 1 phiên khởi động",
                "body": (
                    f"Hôm nay ({daily_series[-1]['label']}) chưa có phiên tập trung nào. "
                    f"Hãy đặt mục tiêu tối thiểu 1 phiên ngắn 15–25 phút ngay đầu buổi để giữ mạch ổn định."
                ),
            }
        else:
            rec2 = {
                "title": "Chuẩn bị sẵn 3 việc cần làm trước giờ bắt đầu",
                "body": (
                    "Mỗi đầu ngày, hãy ghi tối đa 3 việc quan trọng nhất vào danh sách công việc kèm dự án và thẻ tag "
                    "để vào phiên tập trung ngay mà không bị phân tán."
                ),
            }

    # Gợi ý 3: Nhịp nghỉ & mục tiêu bền vững theo xu hướng
    target_sessions = max(3, min(8, math.ceil(avg_sessions_per_active_day) if avg_sessions_per_active_day > 0 else 4))
    tone = trend.get("tone")
    if tone == "up":
        rec3 = {
            "title": f"Giữ nhịp tăng bền vững với mốc {target_sessions} phiên/ngày",
            "body": (
                f"Xu hướng đang đi lên tích cực (trung bình {_format_decimal_vi(avg_sessions_per_active_day)} phiên/ngày có tập trung). "
                f"Hãy luôn giữ đủ 5 phút nghỉ ngắn sau mỗi phiên và 15 phút nghỉ dài sau chu kỳ 4 phiên để tránh kiệt sức."
            ),
        }
    elif tone == "down":
        rec3 = {
            "title": f"Đặt lại mốc nhẹ {max(2, target_sessions - 1)} phiên/ngày để lấy lại nhịp",
            "body": (
                "Khi số phiên có dấu hiệu giảm, đừng cố bù dồn quá nhiều trong một ngày. "
                "Hãy thu gọn thông báo, chọn một công việc nhỏ nhất và hoàn thành trọn vẹn từng chu kỳ ngắn."
            ),
        }
    else:
        rec3 = {
            "title": f"Duy trì chu kỳ 4 phiên và nâng dần lên {target_sessions} phiên/ngày",
            "body": (
                f"Mức trung bình hiện tại là {_format_decimal_vi(avg_sessions_per_active_day)} phiên/ngày có tập trung. "
                f"Sắp xếp 2 phiên buổi sáng + 2 phiên đầu giờ chiều kèm nghỉ dài xen giữa sẽ giúp duy trì sự tỉnh táo cả ngày."
            ),
        }

    return [rec1, rec2, rec3]


def compute_analytics(
    db: Database,
    *,
    period: str = "week",
    ref_date_str: str | None = None,
    range_mode: str | None = None,
) -> dict[str, Any]:
    """Tính toàn bộ số liệu báo cáo năng suất tuần/tháng trực tiếp từ SQLite."""
    today = date.today()
    ref_date = parse_iso_date(ref_date_str, "date") if ref_date_str is not None else today
    effective_range, start_date, end_date, prev_start, prev_end = _resolve_date_window(
        period=period.strip().lower(),
        ref_date=ref_date,
        range_mode=range_mode.strip().lower() if range_mode is not None else None,
    )

    start_iso = start_date.isoformat()
    end_iso = end_date.isoformat()
    prev_start_iso = prev_start.isoformat()
    prev_end_iso = prev_end.isoformat()
    days_count = (end_date - start_date).days + 1

    with db.read_connection() as conn:
        daily_rows = conn.execute(
            """
            SELECT
                session_date,
                COUNT(*) AS sessions,
                COALESCE(SUM(duration_minutes), 0) AS minutes
            FROM focus_sessions
            WHERE mode = 'focus' AND session_date BETWEEN ? AND ?
            GROUP BY session_date
            """,
            (start_iso, end_iso),
        ).fetchall()
        daily_map = {r["session_date"]: (r["sessions"], r["minutes"]) for r in daily_rows}

        daily_series: list[dict[str, Any]] = []
        for offset in range(days_count):
            cur_day = start_date + timedelta(days=offset)
            cur_iso = cur_day.isoformat()
            sessions, minutes = daily_map.get(cur_iso, (0, 0))
            daily_series.append(
                {
                    "date": cur_iso,
                    "label": cur_day.strftime("%d/%m"),
                    "weekday": VIETNAMESE_WEEKDAYS[cur_day.weekday()],
                    "short_weekday": SHORT_WEEKDAYS[cur_day.weekday()],
                    "sessions": sessions,
                    "minutes": minutes,
                    "hours": round(minutes / 60.0, 2),
                    "is_today": cur_day == today,
                }
            )

        total_sessions = sum(d["sessions"] for d in daily_series)
        total_focus_minutes = sum(d["minutes"] for d in daily_series)
        total_focus_hours = round(total_focus_minutes / 60.0, 2)
        active_days = sum(1 for d in daily_series if d["sessions"] > 0)
        avg_sessions_per_day = round(total_sessions / days_count, 2)
        avg_sessions_per_active_day = round(total_sessions / active_days, 2) if active_days > 0 else 0.0

        best_day: dict[str, Any] | None = None
        if total_sessions > 0:
            best_day = max(
                (d for d in daily_series if d["sessions"] > 0),
                key=lambda d: (d["sessions"], d["minutes"], d["date"]),
            )

        project_rows = conn.execute(
            """
            SELECT
                fs.project_id,
                fs.project_name_snapshot AS project_name,
                COALESCE(p.color, ?) AS color,
                COUNT(*) AS sessions,
                COALESCE(SUM(fs.duration_minutes), 0) AS minutes
            FROM focus_sessions fs
            LEFT JOIN projects p ON p.id = fs.project_id
            WHERE fs.mode = 'focus' AND fs.session_date BETWEEN ? AND ?
            GROUP BY fs.project_id, fs.project_name_snapshot
            ORDER BY minutes DESC, sessions DESC, project_name ASC
            """,
            (UNCATEGORIZED_PROJECT_COLOR, start_iso, end_iso),
        ).fetchall()

        by_project = [
            {
                "project_id": r["project_id"],
                "project_name": r["project_name"],
                "color": r["color"],
                "sessions": r["sessions"],
                "minutes": r["minutes"],
                "hours": round(r["minutes"] / 60.0, 2),
                "percentage": (
                    round((r["minutes"] / total_focus_minutes) * 100.0, 1)
                    if total_focus_minutes > 0
                    else 0.0
                ),
            }
            for r in project_rows
        ]

        tag_rows = conn.execute(
            """
            SELECT
                st.tag_name,
                COUNT(*) AS sessions,
                COALESCE(SUM(fs.duration_minutes), 0) AS minutes
            FROM session_tags st
            JOIN focus_sessions fs ON fs.id = st.session_id
            WHERE fs.mode = 'focus' AND fs.session_date BETWEEN ? AND ?
            GROUP BY st.tag_name
            ORDER BY minutes DESC, sessions DESC, st.tag_name ASC
            """,
            (start_iso, end_iso),
        ).fetchall()

        by_tag = [
            {
                "tag_name": r["tag_name"],
                "sessions": r["sessions"],
                "minutes": r["minutes"],
                "hours": round(r["minutes"] / 60.0, 2),
                "percentage": (
                    round((r["minutes"] / total_focus_minutes) * 100.0, 1)
                    if total_focus_minutes > 0
                    else 0.0
                ),
            }
            for r in tag_rows
        ]

        untagged_row = conn.execute(
            """
            SELECT
                COUNT(*) AS untagged_sessions,
                COALESCE(SUM(fs.duration_minutes), 0) AS untagged_minutes
            FROM focus_sessions fs
            WHERE fs.mode = 'focus'
              AND fs.session_date BETWEEN ? AND ?
              AND NOT EXISTS (
                  SELECT 1 FROM session_tags st WHERE st.session_id = fs.id
              )
            """,
            (start_iso, end_iso),
        ).fetchone()
        untagged_sessions = untagged_row["untagged_sessions"] if untagged_row else 0
        untagged_minutes = untagged_row["untagged_minutes"] if untagged_row else 0

        prev_row = conn.execute(
            """
            SELECT
                COUNT(*) AS sessions,
                COALESCE(SUM(duration_minutes), 0) AS minutes
            FROM focus_sessions
            WHERE mode = 'focus' AND session_date BETWEEN ? AND ?
            """,
            (prev_start_iso, prev_end_iso),
        ).fetchone()
        prev_sessions = prev_row["sessions"] if prev_row else 0
        prev_minutes = prev_row["minutes"] if prev_row else 0
        if prev_sessions == 0:
            prev_delta_pct = 100.0 if total_sessions > 0 else 0.0
        else:
            prev_delta_pct = round(((total_sessions - prev_sessions) / prev_sessions) * 100.0, 1)

        previous_period = {
            "start_date": prev_start_iso,
            "end_date": prev_end_iso,
            "total_sessions": prev_sessions,
            "total_focus_minutes": prev_minutes,
            "delta_sessions": total_sessions - prev_sessions,
            "delta_minutes": total_focus_minutes - prev_minutes,
            "delta_pct": prev_delta_pct,
        }

        trend = _evaluate_trend(daily_series, previous_period)
        recommendations = _build_recommendations(
            daily_series=daily_series,
            best_day=best_day,
            by_project=by_project,
            trend=trend,
            avg_sessions_per_active_day=avg_sessions_per_active_day,
        )

        recent_rows = conn.execute(
            """
            SELECT *
            FROM focus_sessions
            WHERE mode = 'focus' AND session_date BETWEEN ? AND ?
            ORDER BY completed_at DESC, id DESC
            LIMIT 20
            """,
            (start_iso, end_iso),
        ).fetchall()
        recent_ids = [r["id"] for r in recent_rows]
        recent_tags_map = Repository.fetch_session_tags_map(conn, recent_ids)
        recent_sessions = [
            Repository.serialize_session(r, recent_tags_map.get(r["id"], []))
            for r in recent_rows
        ]

    return {
        "period": period.strip().lower(),
        "range": effective_range,
        "reference_date": ref_date.isoformat(),
        "start_date": start_iso,
        "end_date": end_iso,
        "days_count": days_count,
        "active_days": active_days,
        "total_sessions": total_sessions,
        "total_focus_minutes": total_focus_minutes,
        "total_focus_hours": total_focus_hours,
        "avg_sessions_per_day": avg_sessions_per_day,
        "avg_sessions_per_active_day": avg_sessions_per_active_day,
        "best_day": best_day,
        "daily_series": daily_series,
        "by_project": by_project,
        "by_tag": by_tag,
        "untagged_sessions": untagged_sessions,
        "untagged_minutes": untagged_minutes,
        "previous_period": previous_period,
        "trend": trend,
        "recommendations": recommendations,
        "recent_sessions": recent_sessions,
    }
