"""Module 3: Aptitude & Reasoning Trainer (Quantitative, Logical, Verbal, DI)."""

from __future__ import annotations

from typing import Any

from app.data.question_bank import APTITUDE_QUESTIONS
from app.database import record_module_attempt
from app.modules.domains_module import validate_domain

VALID_CATEGORIES = {"quantitative", "logical", "verbal", "data_interpretation"}


def get_aptitude_questions(domain: str, category: str | None = None) -> list[dict[str, Any]]:
    """Return aptitude questions for a domain (optionally filtered by category), hiding answer keys."""
    validate_domain(domain)
    if category and category != "all" and category not in VALID_CATEGORIES:
        raise ValueError(f"Unsupported aptitude category '{category}'.")

    items = [
        q
        for q in APTITUDE_QUESTIONS
        if q["domain"] == domain and (not category or category == "all" or q["category"] == category)
    ]
    return [
        {
            "id": q["id"],
            "domain": q["domain"],
            "category": q["category"],
            "difficulty": q["difficulty"],
            "prompt": q["prompt"],
            "options": q["options"],
        }
        for q in items
    ]


def evaluate_aptitude(
    db_path: str,
    domain: str,
    answers: dict[str, int],
    time_spent_seconds: float = 0.0,
    user_id: int = 0,
) -> dict[str, Any]:
    """Grade submitted aptitude responses, compute category breakdown, and save attempt."""
    validate_domain(domain)
    if not isinstance(answers, dict) or not answers:
        raise ValueError("Answers map is required and cannot be empty.")

    question_map = {q["id"]: q for q in APTITUDE_QUESTIONS if q["domain"] == domain}
    # Allow cross-domain lookup if a user submits any known aptitude ID
    all_map = {q["id"]: q for q in APTITUDE_QUESTIONS}

    results: list[dict[str, Any]] = []
    category_totals: dict[str, dict[str, int]] = {}
    correct_count = 0

    for qid, selected_idx in answers.items():
        q = question_map.get(qid) or all_map.get(qid)
        if not q:
            raise ValueError(f"Unknown aptitude question id '{qid}'.")
        is_correct = selected_idx == q["correct_index"]
        if is_correct:
            correct_count += 1

        cat = q["category"]
        if cat not in category_totals:
            category_totals[cat] = {"correct": 0, "total": 0}
        category_totals[cat]["total"] += 1
        if is_correct:
            category_totals[cat]["correct"] += 1

        results.append(
            {
                "id": qid,
                "category": cat,
                "prompt": q["prompt"],
                "selected_index": selected_idx,
                "correct_index": q["correct_index"],
                "is_correct": is_correct,
                "explanation": q["explanation"],
            }
        )

    total = len(results)
    score_pct = round((correct_count / total) * 100, 1) if total else 0.0
    category_breakdown = {
        cat: round((counts["correct"] / counts["total"]) * 100, 1)
        for cat, counts in category_totals.items()
    }

    avg_seconds_per_q = round(time_spent_seconds / total, 1) if total and time_spent_seconds > 0 else 0.0
    pacing_rating = (
        "Fast & Accurate"
        if score_pct >= 75 and 0 < avg_seconds_per_q <= 45
        else "Steady"
        if score_pct >= 50
        else "Needs Timed Practice"
    )

    record_module_attempt(
        db_path=db_path,
        module="aptitude",
        domain=domain,
        score=score_pct,
        max_score=100.0,
        metadata={
            "correct": correct_count,
            "total": total,
            "category_breakdown": category_breakdown,
            "time_spent_seconds": time_spent_seconds,
        },
        user_id=user_id,
    )

    return {
        "domain": domain,
        "score": score_pct,
        "correct_count": correct_count,
        "total_count": total,
        "avg_seconds_per_question": avg_seconds_per_q,
        "pacing_rating": pacing_rating,
        "category_breakdown": category_breakdown,
        "results": results,
    }
