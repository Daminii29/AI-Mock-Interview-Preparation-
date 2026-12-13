"""Module 1: Domain profiles, readiness scoring, and dashboard analytics."""

from __future__ import annotations

from typing import Any

from app.data.question_bank import (
    APTITUDE_QUESTIONS,
    DOMAINS,
    SOFT_SKILLS_SCENARIOS,
    TECHNICAL_CHALLENGES,
)
from app.database import fetch_module_attempts, get_connection


def validate_domain(domain: str) -> dict[str, Any]:
    """Return domain metadata or raise ValueError if unknown."""
    if domain not in DOMAINS:
        raise ValueError(f"Unsupported domain '{domain}'. Valid domains: {', '.join(DOMAINS.keys())}")
    return DOMAINS[domain]


def list_domains() -> list[dict[str, Any]]:
    """List all supported interview domains with content counts."""
    result: list[dict[str, Any]] = []
    for domain_id, info in DOMAINS.items():
        result.append(
            {
                **info,
                "counts": {
                    "aptitude": sum(1 for q in APTITUDE_QUESTIONS if q["domain"] == domain_id),
                    "technical": sum(1 for q in TECHNICAL_CHALLENGES if q["domain"] == domain_id),
                    "soft_skills": sum(1 for q in SOFT_SKILLS_SCENARIOS if q["domain"] == domain_id),
                },
            }
        )
    return result


def compute_streak(dates: list[str]) -> int:
    """Compute consecutive-day streak ending at the most recent activity date."""
    if not dates:
        return 0
    from datetime import date, timedelta

    unique_dates = sorted({date.fromisoformat(d) for d in dates}, reverse=True)
    streak = 1
    for idx in range(len(unique_dates) - 1):
        if unique_dates[idx] - unique_dates[idx + 1] == timedelta(days=1):
            streak += 1
        else:
            break
    return streak


def get_dashboard_summary(
    db_path: str,
    domain: str | None = None,
    user_id: int | None = None,
) -> dict[str, Any]:
    """Aggregate readiness score, module averages, daily streak, and recent activity."""
    if domain:
        validate_domain(domain)

    attempts = fetch_module_attempts(db_path, domain=domain, user_id=user_id, limit=100)

    module_names = ["aptitude", "technical", "soft_skills", "webcam_interview"]
    module_stats: dict[str, dict[str, Any]] = {}
    for mod in module_names:
        mod_attempts = [a for a in attempts if a["module"] == mod]
        if mod_attempts:
            pcts = [round((a["score"] / a["max_score"]) * 100, 1) if a["max_score"] else 0.0 for a in mod_attempts]
            avg_score = round(sum(pcts) / len(pcts), 1)
            best_score = round(max(pcts), 1)
        else:
            avg_score = 0.0
            best_score = 0.0
        module_stats[mod] = {
            "attempts": len(mod_attempts),
            "avg_score": avg_score,
            "best_score": best_score,
        }

    with get_connection(db_path) as conn:
        q_clauses: list[str] = []
        q_params: list[Any] = []
        if user_id is not None:
            q_clauses.append("user_id = ?")
            q_params.append(user_id)
        if domain:
            q_clauses.append("domain = ?")
            q_params.append(domain)
        q_where = f"WHERE {' AND '.join(q_clauses)}" if q_clauses else ""

        quiz_rows = conn.execute(
            f"SELECT domain, quiz_date, score, xp_earned, created_at FROM daily_quiz_attempts {q_where} ORDER BY quiz_date DESC",
            q_params,
        ).fetchall()

        interview_count = conn.execute(
            f"SELECT COUNT(*) AS cnt FROM interview_sessions {q_where}",
            q_params,
        ).fetchone()["cnt"]

    quiz_dates = [row["quiz_date"] for row in quiz_rows]
    streak = compute_streak(quiz_dates)
    total_xp = sum(int(row["xp_earned"]) for row in quiz_rows) + sum(int(a["score"]) for a in attempts)
    quiz_avg = round(sum(float(r["score"]) for r in quiz_rows) / len(quiz_rows), 1) if quiz_rows else 0.0

    # Weighted readiness across active modules + daily quiz
    weighted_inputs = [
        module_stats["aptitude"]["avg_score"],
        module_stats["technical"]["avg_score"],
        module_stats["soft_skills"]["avg_score"],
        module_stats["webcam_interview"]["avg_score"],
        quiz_avg,
    ]
    active_scores = [s for s in weighted_inputs if s > 0]
    readiness_score = round(sum(active_scores) / len(active_scores), 1) if active_scores else 0.0

    return {
        "domain": domain or "all",
        "readiness_score": readiness_score,
        "daily_streak": streak,
        "daily_quizzes_completed": len(quiz_rows),
        "daily_quiz_avg": quiz_avg,
        "interview_sessions_count": int(interview_count),
        "total_xp": total_xp,
        "modules": module_stats,
        "recent_attempts": attempts[:8],
    }
