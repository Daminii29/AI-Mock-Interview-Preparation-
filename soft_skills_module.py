"""Module 5: Soft Skills, Behavioral STAR & Communication Coach."""

from __future__ import annotations

import re
from typing import Any

from app.data.question_bank import SOFT_SKILLS_SCENARIOS
from app.database import record_module_attempt
from app.modules.domains_module import validate_domain

FILLER_PATTERNS = [
    r"\bum+\b",
    r"\buh+\b",
    r"\blike\b",
    r"\byou know\b",
    r"\bbasically\b",
    r"\bactually\b",
    r"\bsort of\b",
    r"\bkind of\b",
]

STAR_MARKERS = {
    "situation": ["when i was", "at my previous", "last year", "during a", "in our team", "project", "context", "situation"],
    "task": ["my role", "responsible for", "goal was", "needed to", "tasked with", "challenge was", "objective"],
    "action": ["i decided", "i built", "i led", "i proposed", "i collaborated", "i implemented", "i spoke", "i organized", "we designed"],
    "result": ["result", "outcome", "reduced", "increased", "improved", "saved", "launched", "resolved", "%", "metrics", "learned"],
}


def get_soft_skills_scenarios(domain: str) -> list[dict[str, Any]]:
    """Return behavioral & soft-skills prompts for a domain."""
    validate_domain(domain)
    return [
        {
            "id": s["id"],
            "domain": s["domain"],
            "focus_area": s["focus_area"],
            "prompt": s["prompt"],
            "star_guidance": s["star_guidance"],
        }
        for s in SOFT_SKILLS_SCENARIOS
        if s["domain"] == domain
    ]


def analyze_communication(text: str, duration_seconds: float = 0.0) -> dict[str, Any]:
    """Analyze STAR structure, filler-word density, ownership voice, and speaking pace."""
    cleaned = re.sub(r"\s+", " ", text.lower()).strip()
    words = cleaned.split()
    word_count = len(words)

    # Filler word count
    filler_hits: dict[str, int] = {}
    total_fillers = 0
    for pattern in FILLER_PATTERNS:
        matches = re.findall(pattern, cleaned)
        if matches:
            label = pattern.replace(r"\b", "").replace("+", "")
            filler_hits[label] = len(matches)
            total_fillers += len(matches)

    filler_rate = round((total_fillers / max(1, word_count)) * 100, 1)

    # STAR detection
    star_detected: dict[str, bool] = {}
    for component, markers in STAR_MARKERS.items():
        star_detected[component] = any(marker in cleaned for marker in markers)

    star_score = round((sum(1 for v in star_detected.values() if v) / 4.0) * 100, 1)

    # Ownership ("I" vs vague passive) and quantitative impact check
    ownership_hits = len(re.findall(r"\bi\b", cleaned))
    has_quant_impact = bool(re.search(r"\d+%|\d+x|\$\d+|\d+\s*(ms|minutes|hours|days|users)", cleaned))

    wpm = round((word_count / duration_seconds) * 60, 1) if duration_seconds > 5 else 0.0
    pace_feedback = (
        "Ideal speaking pace (120–160 WPM)"
        if 115 <= wpm <= 165
        else "Slightly fast — pause between STAR sections"
        if wpm > 165
        else "Measured pace — add brisk momentum on key outcomes"
        if wpm > 0
        else "Typed/untimed submission"
    )

    clarity_score = max(
        10.0,
        min(100.0, 85.0 - filler_rate * 4.0 + (10.0 if has_quant_impact else 0.0) + min(5.0, ownership_hits * 1.5)),
    )

    return {
        "word_count": word_count,
        "filler_count": total_fillers,
        "filler_rate_pct": filler_rate,
        "filler_breakdown": filler_hits,
        "star_components": star_detected,
        "star_score": star_score,
        "has_quantified_result": has_quant_impact,
        "wpm": wpm,
        "pace_feedback": pace_feedback,
        "clarity_score": round(clarity_score, 1),
    }


def evaluate_soft_skills_response(
    db_path: str,
    scenario_id: str,
    answer_text: str,
    duration_seconds: float = 0.0,
    user_id: int = 0,
) -> dict[str, Any]:
    """Evaluate a behavioral/soft-skill answer on STAR structure, domain signals, and clarity."""
    scenario = next((s for s in SOFT_SKILLS_SCENARIOS if s["id"] == scenario_id), None)
    if not scenario:
        raise ValueError(f"Unknown soft-skills scenario id '{scenario_id}'.")

    cleaned = re.sub(r"\s+", " ", answer_text.lower()).strip()
    if not cleaned:
        raise ValueError("answer_text cannot be empty.")

    comm = analyze_communication(answer_text, duration_seconds=duration_seconds)
    expected_signals = scenario["expected_signals"]
    matched_signals = [sig for sig in expected_signals if sig in cleaned]
    signal_score = round((len(matched_signals) / len(expected_signals)) * 100, 1) if expected_signals else 0.0

    length_bonus = min(100.0, (comm["word_count"] / 70.0) * 100.0)
    overall_score = round(
        comm["star_score"] * 0.40
        + comm["clarity_score"] * 0.30
        + signal_score * 0.20
        + length_bonus * 0.10,
        1,
    )
    overall_score = min(100.0, max(10.0, overall_score))

    missing_star = [k.upper() for k, present in comm["star_components"].items() if not present]
    tips: list[str] = []
    if missing_star:
        tips.append(f"Strengthen missing STAR elements: {', '.join(missing_star)}.")
    if not comm["has_quantified_result"]:
        tips.append("Add a concrete metric or measurable outcome (e.g., % faster, hours saved, zero regressions).")
    if comm["filler_count"] > 2:
        tips.append(f"Trim filler words ({comm['filler_count']} detected) by pausing briefly before transitions.")
    if not tips:
        tips.append("Well-structured behavioral response with clear personal ownership and measurable results.")

    record_module_attempt(
        db_path=db_path,
        module="soft_skills",
        domain=scenario["domain"],
        score=overall_score,
        max_score=100.0,
        metadata={
            "scenario_id": scenario_id,
            "focus_area": scenario["focus_area"],
            "star_score": comm["star_score"],
            "filler_count": comm["filler_count"],
        },
        user_id=user_id,
    )

    return {
        "scenario_id": scenario_id,
        "domain": scenario["domain"],
        "focus_area": scenario["focus_area"],
        "score": overall_score,
        "signal_score": signal_score,
        "matched_signals": matched_signals,
        "communication": comm,
        "coaching_tips": tips,
    }
