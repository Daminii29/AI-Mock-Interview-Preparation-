"""Module 2: Daily Quiz & Streak Engine."""

from __future__ import annotations

import hashlib
import json
import random
from datetime import date
from typing import Any

from app.data.question_bank import APTITUDE_QUESTIONS, TECHNICAL_CHALLENGES
from app.database import get_connection, utc_now_iso
from app.modules.domains_module import compute_streak, validate_domain


def _daily_pool_for_domain(domain: str, quiz_date: str) -> list[dict[str, Any]]:
    """Build a deterministic daily set of 5 MCQ questions for the given domain & date."""
    validate_domain(domain)
    apt_items = [
        {**q, "source_module": "aptitude"}
        for q in APTITUDE_QUESTIONS
        if q["domain"] == domain
    ]
    tech_mcqs = [
        {**q, "source_module": "technical"}
        for q in TECHNICAL_CHALLENGES
        if q["domain"] == domain and q["type"] == "mcq"
    ]
    # Also include cross-domain aptitude/tech MCQs if needed to ensure 5 items
    combined = apt_items + tech_mcqs
    if len(combined) < 5:
        extras = [
            {**q, "source_module": "aptitude"}
            for q in APTITUDE_QUESTIONS
            if q["domain"] != domain
        ]
        combined.extend(extras)

    seed = int(hashlib.sha256(f"{domain}:{quiz_date}".encode("utf-8")).hexdigest(), 16)
    rng = random.Random(seed)
    chosen = combined[:5] if len(combined) <= 5 else rng.sample(combined, 5)
    return chosen


def get_daily_quiz(
    db_path: str,
    domain: str,
    quiz_date: str | None = None,
    user_id: int = 0,
) -> dict[str, Any]:
    """Return today's daily quiz (without answer keys) and completion state."""
    target_date = quiz_date or date.today().isoformat()
    pool = _daily_pool_for_domain(domain, target_date)

    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT score, correct_count, total_count, xp_earned, details_json, created_at FROM daily_quiz_attempts WHERE user_id = ? AND domain = ? AND quiz_date = ?",
            (user_id, domain, target_date),
        ).fetchone()
        all_dates = [
            r["quiz_date"]
            for r in conn.execute(
                "SELECT quiz_date FROM daily_quiz_attempts WHERE user_id = ? AND domain = ?",
                (user_id, domain),
            ).fetchall()
        ]

    sanitized_questions = [
        {
            "id": q["id"],
            "source_module": q["source_module"],
            "category": q.get("category") or q.get("topic", "general"),
            "difficulty": q.get("difficulty", "medium"),
            "prompt": q["prompt"],
            "options": q["options"],
        }
        for q in pool
    ]

    previous_result = None
    if existing:
        previous_result = {
            "score": existing["score"],
            "correct_count": existing["correct_count"],
            "total_count": existing["total_count"],
            "xp_earned": existing["xp_earned"],
            "details": json.loads(existing["details_json"]),
            "submitted_at": existing["created_at"],
        }

    return {
        "domain": domain,
        "quiz_date": target_date,
        "completed": existing is not None,
        "streak": compute_streak(all_dates),
        "questions": sanitized_questions,
        "previous_result": previous_result,
    }


def submit_daily_quiz(
    db_path: str,
    domain: str,
    answers: dict[str, int],
    quiz_date: str | None = None,
    user_id: int = 0,
) -> dict[str, Any]:
    """Grade today's daily quiz, award XP, and update streak history."""
    target_date = quiz_date or date.today().isoformat()
    pool = _daily_pool_for_domain(domain, target_date)

    if not isinstance(answers, dict) or not answers:
        raise ValueError("Answers map is required and cannot be empty.")

    correct_count = 0
    details: list[dict[str, Any]] = []
    for q in pool:
        qid = q["id"]
        selected = answers.get(qid)
        is_correct = selected == q["correct_index"]
        if is_correct:
            correct_count += 1
        details.append(
            {
                "id": qid,
                "prompt": q["prompt"],
                "selected_index": selected,
                "correct_index": q["correct_index"],
                "is_correct": is_correct,
                "explanation": q["explanation"],
            }
        )

    total = len(pool)
    score = round((correct_count / total) * 100, 1) if total else 0.0
    xp_earned = correct_count * 25 + (30 if correct_count == total else 10)

    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM daily_quiz_attempts WHERE user_id = ? AND domain = ? AND quiz_date = ?",
            (user_id, domain, target_date),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE daily_quiz_attempts
                SET score = ?, correct_count = ?, total_count = ?, xp_earned = ?, details_json = ?, created_at = ?
                WHERE id = ?
                """,
                (score, correct_count, total, xp_earned, json.dumps(details), utc_now_iso(), existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO daily_quiz_attempts (user_id, domain, quiz_date, score, correct_count, total_count, xp_earned, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (user_id, domain, target_date, score, correct_count, total, xp_earned, json.dumps(details), utc_now_iso()),
            )

        all_dates = [
            r["quiz_date"]
            for r in conn.execute(
                "SELECT quiz_date FROM daily_quiz_attempts WHERE user_id = ? AND domain = ?",
                (user_id, domain),
            ).fetchall()
        ]

    return {
        "domain": domain,
        "quiz_date": target_date,
        "score": score,
        "correct_count": correct_count,
        "total_count": total,
        "xp_earned": xp_earned,
        "streak": compute_streak(all_dates),
        "details": details,
    }
