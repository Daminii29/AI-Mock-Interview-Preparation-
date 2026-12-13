"""Module 4: Technical Knowledge Lab & Rubric Evaluator."""

from __future__ import annotations

import re
from typing import Any

from app.data.question_bank import TECHNICAL_CHALLENGES
from app.database import record_module_attempt
from app.modules.domains_module import validate_domain


def get_technical_challenges(domain: str) -> list[dict[str, Any]]:
    """Return technical challenges (MCQs + open-ended) for a domain without answer keys."""
    validate_domain(domain)
    challenges = [c for c in TECHNICAL_CHALLENGES if c["domain"] == domain]
    sanitized: list[dict[str, Any]] = []
    for c in challenges:
        item = {
            "id": c["id"],
            "domain": c["domain"],
            "type": c["type"],
            "difficulty": c["difficulty"],
            "topic": c["topic"],
            "prompt": c["prompt"],
        }
        if c["type"] == "mcq":
            item["options"] = c["options"]
        sanitized.append(item)
    return sanitized


def _tokenize_lower(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def evaluate_technical_answer(
    db_path: str,
    challenge_id: str,
    answer_text: str = "",
    selected_index: int | None = None,
    user_id: int = 0,
) -> dict[str, Any]:
    """Evaluate either an MCQ selection or an open-ended technical response."""
    challenge = next((c for c in TECHNICAL_CHALLENGES if c["id"] == challenge_id), None)
    if not challenge:
        raise ValueError(f"Unknown technical challenge id '{challenge_id}'.")

    domain = challenge["domain"]

    if challenge["type"] == "mcq":
        if selected_index is None:
            raise ValueError("selected_index is required for MCQ technical challenges.")
        is_correct = selected_index == challenge["correct_index"]
        score = 100.0 if is_correct else 0.0
        feedback = (
            "Correct! " + challenge["explanation"]
            if is_correct
            else f"Incorrect. {challenge['explanation']}"
        )
        result = {
            "challenge_id": challenge_id,
            "domain": domain,
            "type": "mcq",
            "topic": challenge["topic"],
            "score": score,
            "is_correct": is_correct,
            "correct_index": challenge["correct_index"],
            "matched_concepts": challenge["expected_concepts"] if is_correct else [],
            "missing_concepts": [] if is_correct else challenge["expected_concepts"],
            "feedback": feedback,
            "sample_answer": challenge["sample_answer"],
        }
    else:
        cleaned = _tokenize_lower(answer_text)
        if not cleaned:
            raise ValueError("answer_text is required for open-ended technical challenges.")

        expected = challenge["expected_concepts"]
        matched = [concept for concept in expected if concept.lower() in cleaned]
        missing = [concept for concept in expected if concept.lower() not in cleaned]

        concept_coverage = (len(matched) / len(expected)) if expected else 0.0
        word_count = len(cleaned.split())

        # Depth & clarity heuristics: structured reasoning markers and adequate technical detail
        structure_markers = [
            "because",
            "therefore",
            "tradeoff",
            "first",
            "second",
            "however",
            "for example",
            "latency",
            "scale",
            "measure",
        ]
        marker_hits = sum(1 for m in structure_markers if m in cleaned)
        depth_score = min(1.0, word_count / 45.0) * 0.7 + min(1.0, marker_hits / 3.0) * 0.3

        score = round((concept_coverage * 0.7 + depth_score * 0.3) * 100, 1)
        score = min(100.0, max(5.0, score))

        if score >= 80:
            verdict = "Strong senior-level coverage of core concepts and engineering tradeoffs."
        elif score >= 55:
            verdict = "Solid foundation; weave in the missing technical mechanisms and concrete tradeoffs."
        else:
            verdict = "Brief or high-level response. Expand with concrete architecture, mechanisms, and failure handling."

        result = {
            "challenge_id": challenge_id,
            "domain": domain,
            "type": "open_ended",
            "topic": challenge["topic"],
            "score": score,
            "word_count": word_count,
            "concept_coverage_pct": round(concept_coverage * 100, 1),
            "matched_concepts": matched,
            "missing_concepts": missing,
            "feedback": verdict,
            "sample_answer": challenge["sample_answer"],
        }

    record_module_attempt(
        db_path=db_path,
        module="technical",
        domain=domain,
        score=result["score"],
        max_score=100.0,
        metadata={
            "challenge_id": challenge_id,
            "topic": challenge["topic"],
            "type": challenge["type"],
        },
        user_id=user_id,
    )
    return result
