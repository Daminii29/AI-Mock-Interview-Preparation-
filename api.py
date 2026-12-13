"""REST API endpoints for PrepVision AI Mock Interview Platform."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import Blueprint, current_app, jsonify, request, session

from app.modules.aptitude_module import evaluate_aptitude, get_aptitude_questions
from app.modules.auth_module import authenticate_user, get_user_by_id, register_user
from app.modules.daily_quiz_module import get_daily_quiz, submit_daily_quiz
from app.modules.domains_module import get_dashboard_summary, list_domains
from app.modules.soft_skills_module import evaluate_soft_skills_response, get_soft_skills_scenarios
from app.modules.technical_module import evaluate_technical_answer, get_technical_challenges
from app.modules.webcam_interview_module import (
    analyze_webcam_frame,
    get_interview_session_report,
    start_interview_session,
    submit_interview_answer,
)

api_bp = Blueprint("api", __name__, url_prefix="/api")


def _db_path() -> str:
    return current_app.config["DB_PATH"]


def _json_body() -> dict[str, Any]:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")
    return data


def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated user session for protected API routes."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any):
        uid = session.get("user_id")
        if not uid or not get_user_by_id(_db_path(), uid):
            return jsonify({"error": "Authentication required."}), 401
        return fn(*args, **kwargs)

    return wrapper


@api_bp.errorhandler(ValueError)
def handle_value_error(err: ValueError):
    return jsonify({"error": str(err)}), 400


@api_bp.errorhandler(PermissionError)
def handle_permission_error(err: PermissionError):
    return jsonify({"error": str(err)}), 401


@api_bp.errorhandler(LookupError)
def handle_lookup_error(err: LookupError):
    return jsonify({"error": str(err)}), 404


@api_bp.get("/health")
def health_check():
    """Health check endpoint reporting service and computer-vision readiness."""
    return jsonify(
        {
            "status": "ok",
            "service": "PrepVision AI Mock Interview Platform",
            "modules": 6,
            "vision_enabled": True,
        }
    )


@api_bp.get("/domains")
def api_list_domains():
    """Return supported career domains and available question counts."""
    return jsonify({"domains": list_domains()})


@api_bp.post("/auth/register")
def api_register():
    """Register a new user account and start an authenticated session."""
    data = _json_body()
    user = register_user(
        _db_path(),
        full_name=data.get("full_name", ""),
        email=data.get("email", ""),
        password=data.get("password", ""),
        preferred_domain=data.get("preferred_domain", "software_engineering"),
    )
    session["user_id"] = user["id"]
    return jsonify({"user": user}), 201


@api_bp.post("/auth/login")
def api_login():
    """Authenticate an existing user and create a session cookie."""
    data = _json_body()
    user = authenticate_user(
        _db_path(),
        email=data.get("email", ""),
        password=data.get("password", ""),
    )
    session["user_id"] = user["id"]
    return jsonify({"user": user})


@api_bp.post("/auth/logout")
def api_logout():
    """Clear the current user session."""
    session.clear()
    return jsonify({"status": "logged_out"})


@api_bp.get("/auth/me")
@login_required
def api_me():
    """Return the currently authenticated user profile."""
    user = get_user_by_id(_db_path(), session["user_id"])
    return jsonify({"user": user})


@api_bp.get("/dashboard")
@login_required
def api_dashboard():
    """Return aggregated readiness score, daily streak, and module performance."""
    domain = request.args.get("domain") or None
    summary = get_dashboard_summary(_db_path(), domain=domain, user_id=session["user_id"])
    return jsonify(summary)


@api_bp.get("/daily-quiz")
@login_required
def api_get_daily_quiz():
    """Fetch today's domain-tailored daily quiz."""
    domain = request.args.get("domain", "software_engineering")
    quiz_date = request.args.get("date") or None
    return jsonify(get_daily_quiz(_db_path(), domain=domain, quiz_date=quiz_date, user_id=session["user_id"]))


@api_bp.post("/daily-quiz/submit")
@login_required
def api_submit_daily_quiz():
    """Grade daily quiz answers and update streak."""
    data = _json_body()
    domain = data.get("domain", "software_engineering")
    answers = data.get("answers", {})
    quiz_date = data.get("date") or None
    result = submit_daily_quiz(
        _db_path(),
        domain=domain,
        answers=answers,
        quiz_date=quiz_date,
        user_id=session["user_id"],
    )
    return jsonify(result)


@api_bp.get("/aptitude/questions")
@login_required
def api_get_aptitude():
    """Fetch aptitude questions filtered by domain and optional category."""
    domain = request.args.get("domain", "software_engineering")
    category = request.args.get("category") or None
    questions = get_aptitude_questions(domain=domain, category=category)
    return jsonify({"domain": domain, "category": category or "all", "questions": questions})


@api_bp.post("/aptitude/submit")
@login_required
def api_submit_aptitude():
    """Evaluate aptitude test submission and return category breakdown."""
    data = _json_body()
    domain = data.get("domain", "software_engineering")
    answers = data.get("answers", {})
    time_spent = float(data.get("time_spent_seconds", 0.0))
    result = evaluate_aptitude(
        _db_path(),
        domain=domain,
        answers=answers,
        time_spent_seconds=time_spent,
        user_id=session["user_id"],
    )
    return jsonify(result)


@api_bp.get("/technical/challenges")
@login_required
def api_get_technical():
    """Fetch domain-specific technical knowledge challenges."""
    domain = request.args.get("domain", "software_engineering")
    challenges = get_technical_challenges(domain=domain)
    return jsonify({"domain": domain, "challenges": challenges})


@api_bp.post("/technical/evaluate")
@login_required
def api_evaluate_technical():
    """Evaluate a technical challenge answer against key concepts and rubric."""
    data = _json_body()
    challenge_id = data.get("challenge_id", "")
    answer_text = data.get("answer_text", "")
    selected_index = data.get("selected_index")
    result = evaluate_technical_answer(
        _db_path(),
        challenge_id=challenge_id,
        answer_text=answer_text,
        selected_index=selected_index,
        user_id=session["user_id"],
    )
    return jsonify(result)


@api_bp.get("/soft-skills/scenarios")
@login_required
def api_get_soft_skills():
    """Fetch behavioral and soft-skill coaching scenarios for a domain."""
    domain = request.args.get("domain", "software_engineering")
    scenarios = get_soft_skills_scenarios(domain=domain)
    return jsonify({"domain": domain, "scenarios": scenarios})


@api_bp.post("/soft-skills/evaluate")
@login_required
def api_evaluate_soft_skills():
    """Evaluate soft-skills response for STAR structure, filler words, and clarity."""
    data = _json_body()
    scenario_id = data.get("scenario_id", "")
    answer_text = data.get("answer_text", "")
    duration_seconds = float(data.get("duration_seconds", 0.0))
    result = evaluate_soft_skills_response(
        _db_path(),
        scenario_id=scenario_id,
        answer_text=answer_text,
        duration_seconds=duration_seconds,
        user_id=session["user_id"],
    )
    return jsonify(result)


@api_bp.post("/interview/start")
@login_required
def api_start_interview():
    """Start a new webcam mock interview session for the selected domain."""
    data = _json_body()
    domain = data.get("domain", "software_engineering")
    difficulty = data.get("difficulty", "mid")
    candidate_name = data.get("candidate_name", "Candidate")
    session_data = start_interview_session(
        _db_path(),
        domain=domain,
        difficulty=difficulty,
        candidate_name=candidate_name,
        user_id=session["user_id"],
    )
    return jsonify(session_data), 201


@api_bp.post("/interview/analyze-frame")
@login_required
def api_analyze_frame():
    """Analyze a webcam frame for lighting, focus, and framing presence."""
    data = _json_body()
    image_base64 = data.get("image_base64", "")
    metrics = analyze_webcam_frame(image_base64)
    return jsonify(metrics)


@api_bp.post("/interview/submit-answer")
@login_required
def api_submit_interview_answer():
    """Submit and grade an interview answer with optional webcam metrics."""
    data = _json_body()
    session_id = data.get("session_id", "")
    question_id = data.get("question_id", "")
    answer_text = data.get("answer_text", "")
    duration_seconds = float(data.get("duration_seconds", 0.0))
    camera_metrics = data.get("camera_metrics")
    result = submit_interview_answer(
        _db_path(),
        session_id=session_id,
        question_id=question_id,
        answer_text=answer_text,
        duration_seconds=duration_seconds,
        camera_metrics=camera_metrics,
        user_id=session["user_id"],
    )
    return jsonify(result)


@api_bp.get("/interview/sessions/<session_id>")
@login_required
def api_get_interview_session(session_id: str):
    """Retrieve complete interview session report and rubric feedback."""
    report = get_interview_session_report(_db_path(), session_id=session_id)
    return jsonify(report)
