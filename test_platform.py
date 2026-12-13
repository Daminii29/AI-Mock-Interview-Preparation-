"""Comprehensive automated test suite (21 meaningful test cases) for PrepVision AI."""

from __future__ import annotations

import base64
import os
import tempfile
import unittest

import cv2
import numpy as np

from app import create_app
from app.data.question_bank import APTITUDE_QUESTIONS, TECHNICAL_CHALLENGES
from app.modules.domains_module import compute_streak


def _encode_synthetic_frame(brightness: int, with_subject: bool = True) -> str:
    """Create a synthetic BGR image encoded as base64 JPEG for OpenCV frame tests."""
    img = np.full((240, 320, 3), brightness, dtype=np.uint8)
    if with_subject:
        cv2.rectangle(img, (110, 45), (210, 170), (145, 165, 200), -1)
        cv2.circle(img, (160, 95), 32, (130, 150, 195), -1)
        cv2.circle(img, (148, 88), 4, (30, 30, 30), -1)
        cv2.circle(img, (172, 88), 4, (30, 30, 30), -1)
        cv2.line(img, (148, 110), (172, 110), (40, 40, 40), 2)
    ok, buf = cv2.imencode(".jpg", img)
    assert ok
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode("ascii")


class PrepVisionPlatformTestCase(unittest.TestCase):
    """End-to-end API, authentication, and module logic tests with isolated SQLite DB."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_prepvision.db")
        self.app = create_app({"TESTING": True, "DB_PATH": self.db_path})
        self.client = self.app.test_client()
        reg = self.client.post(
            "/api/auth/register",
            json={
                "full_name": "Alex Rivera",
                "email": "alex@example.com",
                "password": "securepassword123",
                "preferred_domain": "software_engineering",
            },
        )
        self.assertEqual(reg.status_code, 201)

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    # 1. Unauthenticated root redirects to /login and login page contains no demo login copy
    def test_01_unauthenticated_root_redirects_to_login(self) -> None:
        anon = self.app.test_client()
        root_res = anon.get("/", follow_redirects=False)
        self.assertEqual(root_res.status_code, 302)
        self.assertIn("/login", root_res.headers["Location"])

        login_res = anon.get("/login")
        self.assertEqual(login_res.status_code, 200)
        self.assertIn(b"Sign In", login_res.data)
        self.assertNotIn(b"demo", login_res.data.lower())

    # 2. Unauthenticated protected API calls return HTTP 401
    def test_02_unauthenticated_api_returns_401(self) -> None:
        anon = self.app.test_client()
        res = anon.get("/api/dashboard")
        self.assertEqual(res.status_code, 401)

    # 3. Full register -> me -> logout -> wrong password -> login -> duplicate email flow
    def test_03_register_login_logout_flow(self) -> None:
        anon = self.app.test_client()
        r1 = anon.post(
            "/api/auth/register",
            json={
                "full_name": "Priya Nair",
                "email": "priya@example.com",
                "password": "mypassword99",
                "preferred_domain": "data_science_ai",
            },
        )
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(anon.get("/api/auth/me").get_json()["user"]["email"], "priya@example.com")

        self.assertEqual(anon.post("/api/auth/logout").status_code, 200)
        self.assertEqual(anon.get("/api/auth/me").status_code, 401)

        bad_login = anon.post(
            "/api/auth/login",
            json={"email": "priya@example.com", "password": "wrongpassword"},
        )
        self.assertEqual(bad_login.status_code, 401)

        good_login = anon.post(
            "/api/auth/login",
            json={"email": "priya@example.com", "password": "mypassword99"},
        )
        self.assertEqual(good_login.status_code, 200)
        self.assertEqual(good_login.get_json()["user"]["full_name"], "Priya Nair")

        dup = anon.post(
            "/api/auth/register",
            json={
                "full_name": "Priya Duplicate",
                "email": "priya@example.com",
                "password": "anotherpassword",
            },
        )
        self.assertEqual(dup.status_code, 400)

    # 4. Authenticated index HTML page renders cleanly with user context
    def test_04_authenticated_index_page_renders(self) -> None:
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"PrepVision AI", res.data)
        self.assertIn(b"Alex Rivera", res.data)

    # 5. Health endpoint returns active vision & module count
    def test_05_health_endpoint(self) -> None:
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertTrue(data["vision_enabled"])
        self.assertGreaterEqual(data["modules"], 5)

    # 6. Domains endpoint returns 6 domains with per-module question counts
    def test_06_domains_listing_and_counts(self) -> None:
        res = self.client.get("/api/domains")
        self.assertEqual(res.status_code, 200)
        domains = res.get_json()["domains"]
        self.assertEqual(len(domains), 6)
        for d in domains:
            self.assertGreaterEqual(d["counts"]["aptitude"], 4)
            self.assertGreaterEqual(d["counts"]["technical"], 4)
            self.assertGreaterEqual(d["counts"]["soft_skills"], 3)

    # 7. Invalid domain query returns HTTP 400
    def test_07_invalid_domain_returns_400(self) -> None:
        res = self.client.get("/api/dashboard?domain=unknown_domain")
        self.assertEqual(res.status_code, 400)
        self.assertIn("Unsupported domain", res.get_json()["error"])

    # 8. Daily quiz hides answer keys and is deterministic for a domain + date
    def test_08_daily_quiz_deterministic_and_sanitized(self) -> None:
        res1 = self.client.get("/api/daily-quiz?domain=data_science_ai&date=2026-12-12")
        res2 = self.client.get("/api/daily-quiz?domain=data_science_ai&date=2026-12-12")
        self.assertEqual(res1.status_code, 200)
        q1 = res1.get_json()["questions"]
        q2 = res2.get_json()["questions"]
        self.assertEqual(len(q1), 5)
        self.assertEqual([x["id"] for x in q1], [x["id"] for x in q2])
        for q in q1:
            self.assertNotIn("correct_index", q)

    # 9. Daily quiz submission grades accurately and computes consecutive-day streak
    def test_09_daily_quiz_submit_and_streak(self) -> None:
        all_mcqs = {q["id"]: q["correct_index"] for q in APTITUDE_QUESTIONS}
        all_mcqs.update({c["id"]: c["correct_index"] for c in TECHNICAL_CHALLENGES if c["type"] == "mcq"})

        quiz_d1 = self.client.get("/api/daily-quiz?domain=software_engineering&date=2026-12-11").get_json()
        ans_d1 = {q["id"]: all_mcqs[q["id"]] for q in quiz_d1["questions"]}
        sub1 = self.client.post(
            "/api/daily-quiz/submit",
            json={"domain": "software_engineering", "date": "2026-12-11", "answers": ans_d1},
        )
        self.assertEqual(sub1.status_code, 200)
        self.assertEqual(sub1.get_json()["score"], 100.0)
        self.assertEqual(sub1.get_json()["streak"], 1)

        quiz_d2 = self.client.get("/api/daily-quiz?domain=software_engineering&date=2026-12-12").get_json()
        ans_d2 = {q["id"]: all_mcqs[q["id"]] for q in quiz_d2["questions"]}
        sub2 = self.client.post(
            "/api/daily-quiz/submit",
            json={"domain": "software_engineering", "date": "2026-12-12", "answers": ans_d2},
        )
        self.assertEqual(sub2.status_code, 200)
        self.assertEqual(sub2.get_json()["streak"], 2)

    # 10. Streak helper handles non-consecutive gaps properly
    def test_10_streak_calculation_gap_handling(self) -> None:
        self.assertEqual(compute_streak(["2026-12-12", "2026-12-11", "2026-12-09"]), 2)
        self.assertEqual(compute_streak([]), 0)

    # 11. Aptitude filtering by category returns only matching category items
    def test_11_aptitude_category_filter(self) -> None:
        res = self.client.get("/api/aptitude/questions?domain=cybersecurity&category=quantitative")
        self.assertEqual(res.status_code, 200)
        questions = res.get_json()["questions"]
        self.assertGreaterEqual(len(questions), 1)
        self.assertTrue(all(q["category"] == "quantitative" for q in questions))

    # 12. Aptitude evaluation returns category breakdown and pacing rating
    def test_12_aptitude_submit_scoring_and_breakdown(self) -> None:
        swe_apt = [q for q in APTITUDE_QUESTIONS if q["domain"] == "software_engineering"]
        answers = {
            swe_apt[0]["id"]: swe_apt[0]["correct_index"],
            swe_apt[1]["id"]: (swe_apt[1]["correct_index"] + 1) % 4,
        }
        res = self.client.post(
            "/api/aptitude/submit",
            json={"domain": "software_engineering", "answers": answers, "time_spent_seconds": 60},
        )
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["score"], 50.0)
        self.assertEqual(data["correct_count"], 1)
        self.assertEqual(data["category_breakdown"][swe_apt[0]["category"]], 100.0)
        self.assertEqual(data["category_breakdown"][swe_apt[1]["category"]], 0.0)

    # 13. Aptitude rejects empty payload with 400
    def test_13_aptitude_rejects_empty_answers(self) -> None:
        res = self.client.post("/api/aptitude/submit", json={"domain": "software_engineering", "answers": {}})
        self.assertEqual(res.status_code, 400)

    # 14. Technical challenge rubric rewards comprehensive answers over superficial ones
    def test_14_technical_open_ended_rubric_discrimination(self) -> None:
        strong_answer = (
            "First, I use Redis with an atomic Lua script implementing a sliding window or token bucket "
            "because race conditions break naive read-modify-write counters. For example, setting a TTL "
            "cleans stale keys while keeping latency low under high scale."
        )
        weak_answer = "Just count requests in memory."

        res_strong = self.client.post(
            "/api/technical/evaluate",
            json={"challenge_id": "tech_swe_1", "answer_text": strong_answer},
        )
        res_weak = self.client.post(
            "/api/technical/evaluate",
            json={"challenge_id": "tech_swe_1", "answer_text": weak_answer},
        )
        self.assertEqual(res_strong.status_code, 200)
        self.assertEqual(res_weak.status_code, 200)
        self.assertGreater(res_strong.get_json()["score"], res_weak.get_json()["score"] + 35)
        self.assertIn("redis", res_strong.get_json()["matched_concepts"])

    # 15. Technical MCQ evaluation validates correctness
    def test_15_technical_mcq_evaluation(self) -> None:
        res = self.client.post(
            "/api/technical/evaluate",
            json={"challenge_id": "tech_cloud_3", "selected_index": 0},
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.get_json()["is_correct"])
        self.assertEqual(res.get_json()["score"], 100.0)

    # 16. Soft skills STAR & filler-word analyzer detects STAR parts and fillers
    def test_16_soft_skills_star_and_filler_detection(self) -> None:
        star_text = (
            "When I was leading our API migration project, my goal was to reduce latency. "
            "I decided to collaborate with database engineers, listen to tradeoffs, and build a prototype "
            "with data benchmarks. As a result, we reduced p95 latency by 40% with measurable team impact."
        )
        filler_text = "Um basically like I guess uh we sort of talked about it you know actually."

        res_star = self.client.post(
            "/api/soft-skills/evaluate",
            json={"scenario_id": "soft_swe_1", "answer_text": star_text, "duration_seconds": 40},
        )
        res_filler = self.client.post(
            "/api/soft-skills/evaluate",
            json={"scenario_id": "soft_swe_1", "answer_text": filler_text, "duration_seconds": 30},
        )
        self.assertEqual(res_star.status_code, 200)
        self.assertEqual(res_filler.status_code, 200)

        star_data = res_star.get_json()
        filler_data = res_filler.get_json()
        self.assertEqual(star_data["communication"]["star_score"], 100.0)
        self.assertTrue(star_data["communication"]["has_quantified_result"])
        self.assertGreaterEqual(filler_data["communication"]["filler_count"], 5)
        self.assertGreater(star_data["score"], filler_data["score"] + 30)

    # 17. OpenCV webcam frame analyzer distinguishes well-lit framed image vs dark blank image
    def test_17_webcam_frame_analysis_lighting_and_presence(self) -> None:
        good_frame = _encode_synthetic_frame(brightness=120, with_subject=True)
        dark_frame = _encode_synthetic_frame(brightness=12, with_subject=False)

        res_good = self.client.post("/api/interview/analyze-frame", json={"image_base64": good_frame})
        res_dark = self.client.post("/api/interview/analyze-frame", json={"image_base64": dark_frame})
        self.assertEqual(res_good.status_code, 200)
        self.assertEqual(res_dark.status_code, 200)

        good_metrics = res_good.get_json()
        dark_metrics = res_dark.get_json()
        self.assertEqual(good_metrics["lighting_status"], "Well Lit")
        self.assertEqual(dark_metrics["lighting_status"], "Too Dark")
        self.assertTrue(good_metrics["subject_detected"])
        self.assertFalse(dark_metrics["subject_detected"])
        self.assertGreater(good_metrics["presence_score"], dark_metrics["presence_score"])

    # 18. Webcam frame analyzer rejects corrupted base64 gracefully
    def test_18_webcam_frame_invalid_base64_returns_400(self) -> None:
        res = self.client.post("/api/interview/analyze-frame", json={"image_base64": "not-valid-base64!!!"})
        self.assertEqual(res.status_code, 400)

    # 19. Full webcam mock interview lifecycle: start -> submit answers -> completed report
    def test_19_full_interview_session_lifecycle(self) -> None:
        start_res = self.client.post(
            "/api/interview/start",
            json={"domain": "product_management", "difficulty": "senior", "candidate_name": "Jordan"},
        )
        self.assertEqual(start_res.status_code, 201)
        session = start_res.get_json()
        sid = session["session_id"]
        questions = session["questions"]
        self.assertGreaterEqual(len(questions), 3)

        for q in questions:
            sub = self.client.post(
                "/api/interview/submit-answer",
                json={
                    "session_id": sid,
                    "question_id": q["question_id"],
                    "answer_text": (
                        "When I was leading growth, my goal was to segment the funnel by platform and release "
                        "telemetry because retention dropped. I collaborated with user research and reduced churn by 18%."
                    ),
                    "duration_seconds": 45,
                    "camera_metrics": {"presence_score": 88.0, "lighting_status": "Well Lit"},
                },
            )
            self.assertEqual(sub.status_code, 200)
            self.assertIn("rubric", sub.get_json())

        report_res = self.client.get(f"/api/interview/sessions/{sid}")
        self.assertEqual(report_res.status_code, 200)
        report = report_res.get_json()
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["answered_questions"], len(questions))
        self.assertGreater(report["average_score"], 50.0)

    # 20. Missing interview session returns 404
    def test_20_missing_interview_session_returns_404(self) -> None:
        res = self.client.get("/api/interview/sessions/nonexistent999")
        self.assertEqual(res.status_code, 404)

    # 21. Dashboard aggregates persisted scores across modules per user
    def test_21_dashboard_aggregates_all_modules(self) -> None:
        self.client.post(
            "/api/technical/evaluate",
            json={"challenge_id": "tech_fin_3", "selected_index": 0},
        )
        self.client.post(
            "/api/soft-skills/evaluate",
            json={
                "scenario_id": "soft_fin_1",
                "answer_text": "When I was an analyst, my goal was to validate data and drive a decision. I led a sensitivity review and improved margin by 12%.",
                "duration_seconds": 35,
            },
        )
        dash = self.client.get("/api/dashboard?domain=finance_analytics")
        self.assertEqual(dash.status_code, 200)
        data = dash.get_json()
        self.assertGreater(data["readiness_score"], 0.0)
        self.assertEqual(data["modules"]["technical"]["attempts"], 1)
        self.assertEqual(data["modules"]["soft_skills"]["attempts"], 1)
        self.assertGreater(data["total_xp"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
