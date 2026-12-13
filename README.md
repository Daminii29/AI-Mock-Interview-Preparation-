# PrepVision AI — Webcam Mock Interview & Readiness Platform

PrepVision AI is a full-stack web application for domain-tailored interview preparation featuring live webcam presence analysis, voice-to-text capture, daily streak quizzes, aptitude drills, technical knowledge evaluation, and STAR soft-skills coaching.

## 6 Functional Modules

1. **Readiness Hub (`app/modules/domains_module.py`)** — 6 career domains (`software_engineering`, `data_science_ai`, `cloud_devops`, `cybersecurity`, `product_management`, `finance_analytics`), aggregated readiness score, module mastery breakdown, and recent activity feed.
2. **Webcam AI Mock Interview Studio (`app/modules/webcam_interview_module.py`)** — Browser WebRTC webcam & microphone preview, local answer recording/playback, Web Speech API live transcription (with typed fallback), OpenCV (`cv2`) + NumPy frame analysis (lighting, contrast, sharpness, framing/presence), and multi-round rubric grading.
3. **Daily Quiz & Streak Engine (`app/modules/daily_quiz_module.py`)** — Deterministic daily 5-question domain quiz, consecutive-day streak tracking, XP rewards, and rationales.
4. **Aptitude & Reasoning Trainer (`app/modules/aptitude_module.py`)** — Category-filtered quantitative, logical, verbal, and data interpretation drills with pacing and category accuracy breakdowns.
5. **Technical Knowledge Lab (`app/modules/technical_module.py`)** — Domain MCQs and open-ended architecture/system questions scored against expected technical concepts and reasoning depth.
6. **Soft Skills & STAR Coach (`app/modules/soft_skills_module.py`)** — Behavioral prompts evaluated for STAR completeness (Situation, Task, Action, Result), filler-word density, speaking pace (WPM), and actionable coaching tips.

## REST API Endpoints (15)

- `GET /api/health`
- `GET /api/domains`
- `GET /api/dashboard`
- `GET /api/daily-quiz`
- `POST /api/daily-quiz/submit`
- `GET /api/aptitude/questions`
- `POST /api/aptitude/submit`
- `GET /api/technical/challenges`
- `POST /api/technical/evaluate`
- `GET /api/soft-skills/scenarios`
- `POST /api/soft-skills/evaluate`
- `POST /api/interview/start`
- `POST /api/interview/analyze-frame`
- `POST /api/interview/submit-answer`
- `GET /api/interview/sessions/<session_id>`

## Running Locally

```powershell
python run.py
```

Then open `http://127.0.0.1:5050` in your browser.

## Running Automated Tests (18 Test Cases)

```powershell
python -m unittest discover -s tests -v
```

## Deploying from GitHub

This repository includes ready-to-use deployment files:
- **GitHub Actions CI**: `.github/workflows/ci.yml` runs all 18 tests on every push/PR.
- **Render**: `render.yaml` (`gunicorn wsgi:app`) with health check at `/api/health`.
- **Docker**: `Dockerfile` builds a production Python 3.12 container with OpenCV system libs.
- **Railway / Heroku**: `Procfile` + `wsgi.py`.
- **Vercel**: `vercel.json` + `api/index.py` (Note: `opencv-contrib-python` may exceed Vercel's 250 MB serverless bundle limit; Render, Railway, or Docker is recommended for full OpenCV frame analysis).

### Push to GitHub
```bash
git init
git add .
git commit -m "Initial commit: PrepVision AI Mock Interview Platform"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```

