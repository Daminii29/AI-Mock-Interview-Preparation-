"""Module 6: Webcam AI Mock Interview Orchestrator & OpenCV Visual Frame Analyzer."""

from __future__ import annotations

import base64
import json
import uuid
from typing import Any

import cv2
import numpy as np

from app.data.question_bank import APTITUDE_QUESTIONS, SOFT_SKILLS_SCENARIOS, TECHNICAL_CHALLENGES
from app.database import get_connection, record_module_attempt, utc_now_iso
from app.modules.domains_module import validate_domain
from app.modules.soft_skills_module import analyze_communication

VALID_DIFFICULTIES = {"entry", "mid", "senior"}


def analyze_webcam_frame(image_base64: str) -> dict[str, Any]:
    """
    Analyze a captured webcam frame using OpenCV & NumPy.

    Evaluates lighting brightness, contrast, Laplacian sharpness, and center-region
    subject framing without requiring external model downloads.
    """
    if not image_base64 or not isinstance(image_base64, str):
        raise ValueError("image_base64 is required.")

    payload = image_base64.split(",", 1)[1] if "," in image_base64 else image_base64
    try:
        raw_bytes = base64.b64decode(payload, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 image payload.") from exc

    arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None or frame.size == 0:
        raise ValueError("Could not decode image bytes.")

    height, width = frame.shape[:2]
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    mean_brightness = float(np.mean(gray))
    contrast_std = float(np.std(gray))
    sharpness_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    # Lighting rating (ideal indoor webcam luminance ~75-185)
    if mean_brightness < 45:
        lighting_status = "Too Dark"
        lighting_score = max(15.0, (mean_brightness / 45.0) * 60.0)
    elif mean_brightness > 215:
        lighting_status = "Overexposed"
        lighting_score = max(40.0, 100.0 - (mean_brightness - 215) * 1.5)
    else:
        lighting_status = "Well Lit"
        distance_from_ideal = abs(mean_brightness - 125.0)
        lighting_score = max(70.0, 100.0 - distance_from_ideal * 0.35)

    # Focus / sharpness score
    sharpness_score = min(100.0, max(20.0, (sharpness_var / 120.0) * 100.0))

    # Center-ROI vs periphery edge & skin/presence balance for framing & eye-line proxy
    y1, y2 = int(height * 0.15), int(height * 0.85)
    x1, x2 = int(width * 0.25), int(width * 0.75)
    center_roi = gray[y1:y2, x1:x2]
    edges = cv2.Canny(gray, 50, 150)
    center_edges = float(np.mean(edges[y1:y2, x1:x2])) if center_roi.size else 0.0
    total_edges = float(np.mean(edges)) + 1e-5
    center_focus_ratio = center_edges / total_edges

    # Skin-tone warmth presence in YCrCb inside center upper zone
    ycrcb = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2YCrCb)
    skin_mask = cv2.inRange(ycrcb, np.array([0, 133, 77]), np.array([255, 173, 127]))
    skin_ratio = float(np.mean(skin_mask > 0)) if skin_mask.size else 0.0

    # Presence confidence combines visual contrast, central edge energy, and warmth presence
    subject_detected = (contrast_std > 12.0) and (center_focus_ratio >= 0.75 or skin_ratio >= 0.04)
    if not subject_detected:
        framing_status = "Low Subject Presence / Blank Frame"
        framing_score = 35.0
    elif center_focus_ratio >= 1.05 or skin_ratio >= 0.08:
        framing_status = "Centered & Camera-Ready"
        framing_score = 92.0
    else:
        framing_status = "Present — Adjust Center Framing"
        framing_score = 74.0

    presence_score = round(lighting_score * 0.35 + framing_score * 0.45 + sharpness_score * 0.20, 1)

    tips: list[str] = []
    if lighting_status == "Too Dark":
        tips.append("Increase front-facing light so your face is clearly visible.")
    elif lighting_status == "Overexposed":
        tips.append("Reduce direct backlight or screen glare behind you.")
    if not subject_detected:
        tips.append("Ensure your camera is uncovered and sit centered within the frame.")
    elif framing_score < 85:
        tips.append("Center your shoulders and keep eyes near the upper third of the frame.")
    if sharpness_score < 45:
        tips.append("Clean your camera lens or stabilize your webcam for sharper focus.")
    if not tips:
        tips.append("Great framing, balanced lighting, and steady camera presence.")

    return {
        "resolution": f"{width}x{height}",
        "brightness": round(mean_brightness, 1),
        "contrast": round(contrast_std, 1),
        "sharpness": round(sharpness_var, 1),
        "lighting_status": lighting_status,
        "framing_status": framing_status,
        "subject_detected": bool(subject_detected),
        "presence_score": presence_score,
        "tips": tips,
    }


def start_interview_session(
    db_path: str,
    domain: str,
    difficulty: str = "mid",
    candidate_name: str = "Candidate",
    user_id: int = 0,
) -> dict[str, Any]:
    """Create a multi-round webcam mock interview session tailored to the domain."""
    domain_info = validate_domain(domain)
    if difficulty not in VALID_DIFFICULTIES:
        raise ValueError(f"Unsupported difficulty '{difficulty}'. Choose from: entry, mid, senior.")

    tech_open = [c for c in TECHNICAL_CHALLENGES if c["domain"] == domain and c["type"] == "open_ended"]
    tech_all = [c for c in TECHNICAL_CHALLENGES if c["domain"] == domain]
    soft_items = [s for s in SOFT_SKILLS_SCENARIOS if s["domain"] == domain]
    apt_items = [a for a in APTITUDE_QUESTIONS if a["domain"] == domain]

    selected_questions: list[dict[str, Any]] = []

    if tech_open:
        q = tech_open[0]
        selected_questions.append(
            {
                "question_id": q["id"],
                "round": "Technical Deep-Dive",
                "topic": q["topic"],
                "prompt": q["prompt"],
                "expected_keywords": q["expected_concepts"],
                "recommended_seconds": 120,
            }
        )
    if len(tech_open) > 1:
        q2 = tech_open[1]
        selected_questions.append(
            {
                "question_id": q2["id"],
                "round": "Architecture & Problem Solving",
                "topic": q2["topic"],
                "prompt": q2["prompt"],
                "expected_keywords": q2["expected_concepts"],
                "recommended_seconds": 120,
            }
        )
    elif len(tech_all) > 1:
        q2 = tech_all[1]
        selected_questions.append(
            {
                "question_id": q2["id"],
                "round": "Technical Foundations",
                "topic": q2["topic"],
                "prompt": q2["prompt"],
                "expected_keywords": q2.get("expected_concepts", []),
                "recommended_seconds": 90,
            }
        )

    if soft_items:
        s = soft_items[0]
        selected_questions.append(
            {
                "question_id": s["id"],
                "round": "Behavioral & Soft Skills (STAR)",
                "topic": s["focus_area"],
                "prompt": s["prompt"],
                "expected_keywords": s["expected_signals"],
                "recommended_seconds": 120,
            }
        )

    if apt_items:
        a = apt_items[0]
        selected_questions.append(
            {
                "question_id": a["id"],
                "round": "Analytical Reasoning Check",
                "topic": a["category"].replace("_", " ").title(),
                "prompt": f"Walk through your reasoning verbally: {a['prompt']} Options: {', '.join(a['options'])}",
                "expected_keywords": [a["options"][a["correct_index"]].lower().split()[0], "because", "therefore"],
                "recommended_seconds": 90,
            }
        )

    session_id = str(uuid.uuid4())[:12]
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO interview_sessions (id, user_id, domain, difficulty, candidate_name, questions_json, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'active', ?)
            """,
            (
                session_id,
                user_id,
                domain,
                difficulty,
                candidate_name.strip() or "Candidate",
                json.dumps(selected_questions),
                utc_now_iso(),
            ),
        )

    return {
        "session_id": session_id,
        "domain": domain,
        "domain_name": domain_info["name"],
        "difficulty": difficulty,
        "candidate_name": candidate_name.strip() or "Candidate",
        "questions": [
            {k: v for k, v in q.items() if k != "expected_keywords"}
            for q in selected_questions
        ],
    }


def submit_interview_answer(
    db_path: str,
    session_id: str,
    question_id: str,
    answer_text: str,
    duration_seconds: float = 0.0,
    camera_metrics: dict[str, Any] | None = None,
    user_id: int = 0,
) -> dict[str, Any]:
    """Score an interview response across content, STAR/structure, and webcam delivery."""
    if not answer_text or not answer_text.strip():
        raise ValueError("answer_text is required.")

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, domain, difficulty, candidate_name, questions_json FROM interview_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
    if not row:
        raise LookupError(f"Interview session '{session_id}' not found.")

    questions = json.loads(row["questions_json"])
    question = next((q for q in questions if q["question_id"] == question_id), None)
    if not question:
        raise ValueError(f"Question '{question_id}' does not belong to session '{session_id}'.")

    cleaned = answer_text.lower()
    expected = question.get("expected_keywords", [])
    matched = [kw for kw in expected if kw.lower() in cleaned]
    content_coverage = (len(matched) / len(expected)) * 100.0 if expected else 75.0

    comm = analyze_communication(answer_text, duration_seconds=duration_seconds)
    depth_score = min(100.0, (comm["word_count"] / 55.0) * 100.0)
    relevance_score = round(min(100.0, content_coverage * 0.65 + depth_score * 0.35), 1)
    structure_score = round(max(comm["star_score"], comm["clarity_score"] * 0.8), 1)

    cam = camera_metrics or {}
    presence_score = float(cam.get("presence_score", 78.0))
    presence_score = min(100.0, max(20.0, presence_score))

    overall_score = round(
        relevance_score * 0.45 + structure_score * 0.30 + comm["clarity_score"] * 0.15 + presence_score * 0.10,
        1,
    )

    rubric = {
        "relevance_and_depth": relevance_score,
        "structure_and_star": structure_score,
        "communication_clarity": comm["clarity_score"],
        "camera_presence": round(presence_score, 1),
        "matched_keywords": matched,
        "filler_count": comm["filler_count"],
        "wpm": comm["wpm"],
    }

    feedback_parts: list[str] = []
    if relevance_score >= 75:
        feedback_parts.append("Strong domain relevance and keyword coverage.")
    else:
        missing = [kw for kw in expected if kw not in matched][:4]
        feedback_parts.append(
            f"Deepen technical/domain specificity (consider addressing: {', '.join(missing)})."
            if missing
            else "Expand with concrete mechanisms and measurable tradeoffs."
        )
    if comm["filler_count"] > 2:
        feedback_parts.append(f"Watch filler words ({comm['filler_count']} detected).")
    if presence_score < 65:
        feedback_parts.append("Improve webcam lighting and center framing for stronger executive presence.")

    feedback = " ".join(feedback_parts)

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO interview_answers (
                session_id, question_id, answer_text, duration_seconds,
                overall_score, rubric_json, camera_metrics_json, feedback, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                session_id,
                question_id,
                answer_text.strip(),
                duration_seconds,
                overall_score,
                json.dumps(rubric),
                json.dumps(cam),
                feedback,
                utc_now_iso(),
            ),
        )

        answered_count = conn.execute(
            "SELECT COUNT(DISTINCT question_id) AS cnt FROM interview_answers WHERE session_id = ?",
            (session_id,),
        ).fetchone()["cnt"]
        if answered_count >= len(questions):
            conn.execute("UPDATE interview_sessions SET status = 'completed' WHERE id = ?", (session_id,))

    record_module_attempt(
        db_path=db_path,
        module="webcam_interview",
        domain=row["domain"],
        score=overall_score,
        max_score=100.0,
        metadata={"session_id": session_id, "question_id": question_id, "round": question["round"]},
        user_id=user_id,
    )

    return {
        "session_id": session_id,
        "question_id": question_id,
        "round": question["round"],
        "overall_score": overall_score,
        "rubric": rubric,
        "feedback": feedback,
    }


def get_interview_session_report(db_path: str, session_id: str) -> dict[str, Any]:
    """Return full interview session metadata, per-question evaluations, and summary."""
    with get_connection(db_path) as conn:
        session = conn.execute(
            "SELECT id, domain, difficulty, candidate_name, questions_json, status, created_at FROM interview_sessions WHERE id = ?",
            (session_id,),
        ).fetchone()
        if not session:
            raise LookupError(f"Interview session '{session_id}' not found.")

        answers = conn.execute(
            """
            SELECT question_id, answer_text, duration_seconds, overall_score, rubric_json, camera_metrics_json, feedback, created_at
            FROM interview_answers
            WHERE session_id = ?
            ORDER BY id ASC
            """,
            (session_id,),
        ).fetchall()

    questions = json.loads(session["questions_json"])
    q_lookup = {q["question_id"]: q for q in questions}

    evaluated_answers = []
    for a in answers:
        q_meta = q_lookup.get(a["question_id"], {})
        evaluated_answers.append(
            {
                "question_id": a["question_id"],
                "round": q_meta.get("round", "Interview"),
                "prompt": q_meta.get("prompt", ""),
                "answer_text": a["answer_text"],
                "duration_seconds": a["duration_seconds"],
                "overall_score": a["overall_score"],
                "rubric": json.loads(a["rubric_json"]),
                "camera_metrics": json.loads(a["camera_metrics_json"]),
                "feedback": a["feedback"],
                "created_at": a["created_at"],
            }
        )

    avg_score = (
        round(sum(item["overall_score"] for item in evaluated_answers) / len(evaluated_answers), 1)
        if evaluated_answers
        else 0.0
    )

    readiness_band = (
        "Interview Ready"
        if avg_score >= 80
        else "Strong Contender"
        if avg_score >= 65
        else "Developing — Keep Practicing"
    )

    return {
        "session_id": session["id"],
        "domain": session["domain"],
        "difficulty": session["difficulty"],
        "candidate_name": session["candidate_name"],
        "status": session["status"],
        "total_questions": len(questions),
        "answered_questions": len(evaluated_answers),
        "average_score": avg_score,
        "readiness_band": readiness_band,
        "answers": evaluated_answers,
        "created_at": session["created_at"],
    }
