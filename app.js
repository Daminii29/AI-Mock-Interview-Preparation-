/* PrepVision AI Mock Interview Platform — Frontend Controller */

const state = {
  domains: [],
  currentDomain: "software_engineering",
  mediaStream: null,
  mediaRecorder: null,
  recordedChunks: [],
  audioCtx: null,
  audioRaf: null,
  speechRecognition: null,
  speechActive: false,
  latestCameraMetrics: null,
  frameInterval: null,
  interviewSession: null,
  interviewIndex: 0,
  interviewTimer: null,
  interviewSeconds: 0,
  aptitudeTimer: null,
  aptitudeSeconds: 0,
};

const TAB_META = {
  dashboard: {
    title: "Readiness Hub",
    subtitle: "Track your cross-domain interview readiness across all practice modules.",
  },
  webcam: {
    title: "Webcam AI Mock Interview",
    subtitle: "Live camera presence check, voice transcription, and multi-round rubric grading.",
  },
  "daily-quiz": {
    title: "Daily Domain Quiz",
    subtitle: "Build consistency with 5 fresh domain-calibrated questions every day.",
  },
  aptitude: {
    title: "Aptitude & Reasoning Trainer",
    subtitle: "Sharpen quantitative, logical, verbal, and data interpretation speed.",
  },
  technical: {
    title: "Technical Knowledge Lab",
    subtitle: "Test domain depth with concept coverage grading and senior reference answers.",
  },
  "soft-skills": {
    title: "Soft Skills & STAR Coach",
    subtitle: "Refine Situation–Task–Action–Result storytelling, pacing, and clarity.",
  },
};

function escapeHtml(text) {
  return String(text ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (res.status === 401) {
    window.location.href = "/login";
    throw new Error("Authentication required.");
  }
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function formatTime(sec) {
  const m = String(Math.floor(sec / 60)).padStart(2, "0");
  const s = String(sec % 60).padStart(2, "0");
  return `${m}:${s}`;
}

function currentDomainInfo() {
  return state.domains.find((d) => d.id === state.currentDomain) || null;
}

/* ---------------- Navigation & Domain Init ---------------- */

function switchTab(tabId) {
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabId);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabId}`);
  });
  const meta = TAB_META[tabId] || TAB_META.dashboard;
  document.getElementById("pageTitle").textContent = meta.title;
  document.getElementById("pageSubtitle").textContent = meta.subtitle;

  if (tabId === "dashboard") loadDashboard();
  if (tabId === "daily-quiz") loadDailyQuiz();
  if (tabId === "aptitude") loadAptitude();
  if (tabId === "technical") loadTechnical();
  if (tabId === "soft-skills") loadSoftSkills();
}

async function loadDomains() {
  const data = await apiFetch("/api/domains");
  state.domains = data.domains || [];
  const select = document.getElementById("domainSelect");
  select.innerHTML = state.domains
    .map((d) => `<option value="${escapeHtml(d.id)}">${escapeHtml(d.name)}</option>`)
    .join("");
  select.value = state.currentDomain;
  updateDomainMetadataUI();
}

function updateDomainMetadataUI() {
  const info = currentDomainInfo();
  if (!info) return;
  document.getElementById("domainTagline").textContent = info.tagline;
  document.getElementById("dailyDomainLabel").textContent = info.name;
  document.getElementById("domainPillars").innerHTML = (info.core_pillars || [])
    .map((p) => `<span class="chip">${escapeHtml(p)}</span>`)
    .join("");
}

/* ---------------- Module 1: Dashboard ---------------- */

async function loadDashboard() {
  try {
    const data = await apiFetch(`/api/dashboard?domain=${encodeURIComponent(state.currentDomain)}`);
    document.getElementById("dashReadiness").textContent = `${data.readiness_score}%`;
    document.getElementById("headerReadiness").textContent = `${data.readiness_score}%`;
    document.getElementById("dashStreak").textContent = `${data.daily_streak} day${data.daily_streak === 1 ? "" : "s"}`;
    document.getElementById("sidebarStreak").textContent = `${data.daily_streak} day${data.daily_streak === 1 ? "" : "s"}`;
    document.getElementById("dashDailyCount").textContent = data.daily_quizzes_completed;
    document.getElementById("dashDailyAvg").textContent = `${data.daily_quiz_avg}%`;
    document.getElementById("dashInterviews").textContent = data.interview_sessions_count;
    document.getElementById("dashXp").textContent = data.total_xp;
    document.getElementById("sidebarXp").textContent = `${data.total_xp} XP`;

    const modLabels = {
      webcam_interview: "Webcam Mock Interview",
      aptitude: "Aptitude & Reasoning",
      technical: "Technical Knowledge",
      soft_skills: "Soft Skills & STAR",
    };

    const barsHtml = Object.entries(modLabels)
      .map(([key, label]) => {
        const m = data.modules[key] || { avg_score: 0, attempts: 0 };
        return `
          <div class="bar-row">
            <div class="bar-label">
              <span>${escapeHtml(label)} <small class="muted">(${m.attempts} runs)</small></span>
              <strong>${m.avg_score}%</strong>
            </div>
            <div class="progress-track">
              <div class="progress-fill" style="width: ${Math.min(100, m.avg_score)}%"></div>
            </div>
          </div>
        `;
      })
      .join("");
    document.getElementById("moduleBreakdown").innerHTML = barsHtml;

    const recentEl = document.getElementById("recentAttempts");
    if (!data.recent_attempts.length) {
      recentEl.innerHTML = `<p class="muted">No attempts yet in this domain. Complete a Daily Quiz or Mock Interview to populate insights.</p>`;
    } else {
      recentEl.innerHTML = data.recent_attempts
        .map(
          (a) => `
          <div class="recent-item">
            <span>${escapeHtml(a.module.replace("_", " ").toUpperCase())}</span>
            <strong>${a.score}%</strong>
          </div>
        `
        )
        .join("");
    }
  } catch (err) {
    console.error(err);
  }
}

/* ---------------- Module 2: Webcam Mock Interview ---------------- */

async function enableWebcam() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
    state.mediaStream = stream;
    const video = document.getElementById("webcamVideo");
    video.srcObject = stream;
    document.getElementById("webcamPlaceholder").classList.add("hidden");
    document.getElementById("startCamBtn").disabled = true;
    document.getElementById("stopCamBtn").disabled = false;
    document.getElementById("analyzeFrameBtn").disabled = false;
    document.getElementById("camPresenceBadge").textContent = "Camera Live";
    document.getElementById("camPresenceBadge").className = "badge badge-success";

    startAudioMeter(stream);
    await analyzeCurrentFrame();

    if (state.frameInterval) clearInterval(state.frameInterval);
    state.frameInterval = setInterval(() => {
      if (state.mediaStream) analyzeCurrentFrame();
    }, 12000);
  } catch (err) {
    document.getElementById("visionFeedbackBox").innerHTML =
      `<strong>Camera Notice:</strong> ${escapeHtml(err.message)}. You can continue using text or speech input.`;
  }
}

function stopWebcam() {
  if (state.frameInterval) {
    clearInterval(state.frameInterval);
    state.frameInterval = null;
  }
  if (state.audioRaf) {
    cancelAnimationFrame(state.audioRaf);
    state.audioRaf = null;
  }
  if (state.audioCtx) {
    state.audioCtx.close().catch(() => {});
    state.audioCtx = null;
  }
  if (state.mediaStream) {
    state.mediaStream.getTracks().forEach((t) => t.stop());
    state.mediaStream = null;
  }
  document.getElementById("webcamVideo").srcObject = null;
  document.getElementById("webcamPlaceholder").classList.remove("hidden");
  document.getElementById("startCamBtn").disabled = false;
  document.getElementById("stopCamBtn").disabled = true;
  document.getElementById("analyzeFrameBtn").disabled = true;
  document.getElementById("audioLevelBar").style.width = "0%";
  document.getElementById("camPresenceBadge").textContent = "Camera Idle";
  document.getElementById("camPresenceBadge").className = "badge badge-neutral";
  document.getElementById("camLightingBadge").textContent = "Lighting: —";
}

function startAudioMeter(stream) {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx || !stream.getAudioTracks().length) return;
  const ctx = new AudioCtx();
  const source = ctx.createMediaStreamSource(stream);
  const analyser = ctx.createAnalyser();
  analyser.fftSize = 256;
  source.connect(analyser);
  state.audioCtx = ctx;

  const buffer = new Uint8Array(analyser.frequencyBinCount);
  const bar = document.getElementById("audioLevelBar");
  function tick() {
    analyser.getByteFrequencyData(buffer);
    const avg = buffer.reduce((sum, v) => sum + v, 0) / buffer.length;
    bar.style.width = `${Math.min(100, Math.round((avg / 128) * 100))}%`;
    state.audioRaf = requestAnimationFrame(tick);
  }
  tick();
}

async function analyzeCurrentFrame() {
  const video = document.getElementById("webcamVideo");
  const canvas = document.getElementById("snapshotCanvas");
  if (!state.mediaStream || !video.videoWidth) return;

  canvas.width = 480;
  canvas.height = Math.round((video.videoHeight / video.videoWidth) * 480) || 300;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
  const dataUrl = canvas.toDataURL("image/jpeg", 0.75);

  try {
    const metrics = await apiFetch("/api/interview/analyze-frame", {
      method: "POST",
      body: JSON.stringify({ image_base64: dataUrl }),
    });
    state.latestCameraMetrics = metrics;

    const presBadge = document.getElementById("camPresenceBadge");
    presBadge.textContent = `Presence ${metrics.presence_score}%`;
    presBadge.className = metrics.presence_score >= 70 ? "badge badge-success" : "badge badge-warning";

    const lightBadge = document.getElementById("camLightingBadge");
    lightBadge.textContent = `Lighting: ${metrics.lighting_status}`;
    lightBadge.className = metrics.lighting_status === "Well Lit" ? "badge badge-success" : "badge badge-warning";

    document.getElementById("visionFeedbackBox").innerHTML = `
      <strong>AI Camera Coach (${escapeHtml(metrics.framing_status)}):</strong>
      ${escapeHtml((metrics.tips || []).join(" "))}
      <span class="muted">[Sharpness ${metrics.sharpness} · Contrast ${metrics.contrast}]</span>
    `;
  } catch (err) {
    console.error("Frame analysis failed:", err);
  }
}

function startRecordingAnswer() {
  if (!state.mediaStream || typeof MediaRecorder === "undefined") return;
  try {
    state.recordedChunks = [];
    const recorder = new MediaRecorder(state.mediaStream);
    recorder.ondataavailable = (e) => {
      if (e.data && e.data.size > 0) state.recordedChunks.push(e.data);
    };
    recorder.onstop = () => {
      if (!state.recordedChunks.length) return;
      const blob = new Blob(state.recordedChunks, { type: "video/webm" });
      const playback = document.getElementById("recordedPlayback");
      playback.src = URL.createObjectURL(blob);
      document.getElementById("playbackWrap").classList.remove("hidden");
    };
    recorder.start();
    state.mediaRecorder = recorder;
    document.getElementById("recordingBadge").classList.remove("hidden");
  } catch (e) {
    console.warn("MediaRecorder unavailable:", e);
  }
}

function stopRecordingAnswer() {
  if (state.mediaRecorder && state.mediaRecorder.state !== "inactive") {
    state.mediaRecorder.stop();
  }
  document.getElementById("recordingBadge").classList.add("hidden");
}

function toggleVoiceToText() {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  const btn = document.getElementById("speechToggleBtn");
  if (!SpeechRec) {
    alert("Web Speech API is not supported in this browser. Please type your response in the answer box.");
    return;
  }
  if (state.speechActive && state.speechRecognition) {
    state.speechRecognition.stop();
    state.speechActive = false;
    btn.textContent = "🎙️ Voice-to-Text";
    return;
  }

  const rec = new SpeechRec();
  rec.continuous = true;
  rec.interimResults = false;
  rec.lang = "en-US";
  rec.onresult = (event) => {
    const box = document.getElementById("interviewAnswerInput");
    for (let i = event.resultIndex; i < event.results.length; i++) {
      if (event.results[i].isFinal) {
        box.value = `${box.value} ${event.results[i][0].transcript}`.trim();
      }
    }
  };
  rec.onend = () => {
    state.speechActive = false;
    btn.textContent = "🎙️ Voice-to-Text";
  };
  rec.start();
  state.speechRecognition = rec;
  state.speechActive = true;
  btn.textContent = "⏹ Stop Voice";
}

async function launchInterview() {
  const candidateName = document.getElementById("candidateNameInput").value.trim() || "Candidate";
  const difficulty = document.getElementById("difficultySelect").value;
  try {
    const session = await apiFetch("/api/interview/start", {
      method: "POST",
      body: JSON.stringify({
        domain: state.currentDomain,
        difficulty,
        candidate_name: candidateName,
      }),
    });
    state.interviewSession = session;
    state.interviewIndex = 0;
    document.getElementById("interviewSetup").classList.add("hidden");
    document.getElementById("interviewReportCard").classList.add("hidden");
    document.getElementById("interviewActive").classList.remove("hidden");
    renderCurrentInterviewQuestion();
  } catch (err) {
    alert(err.message);
  }
}

function renderCurrentInterviewQuestion() {
  const session = state.interviewSession;
  if (!session) return;
  const q = session.questions[state.interviewIndex];
  document.getElementById("interviewRoundBadge").textContent =
    `Question ${state.interviewIndex + 1}/${session.questions.length} · ${q.round}`;
  document.getElementById("interviewTopic").textContent = q.topic;
  document.getElementById("interviewPrompt").textContent = q.prompt;
  document.getElementById("interviewAnswerInput").value = "";
  document.getElementById("interviewFeedbackCard").classList.add("hidden");
  document.getElementById("nextInterviewQuestionBtn").classList.add("hidden");

  if (state.interviewTimer) clearInterval(state.interviewTimer);
  state.interviewSeconds = 0;
  document.getElementById("interviewTimer").textContent = "00:00";
  state.interviewTimer = setInterval(() => {
    state.interviewSeconds += 1;
    document.getElementById("interviewTimer").textContent = formatTime(state.interviewSeconds);
  }, 1000);

  if (state.mediaStream) startRecordingAnswer();
}

async function submitCurrentInterviewAnswer() {
  const session = state.interviewSession;
  if (!session) return;
  const q = session.questions[state.interviewIndex];
  const answerText = document.getElementById("interviewAnswerInput").value.trim();
  if (!answerText) {
    alert("Please enter or dictate your answer before submitting.");
    return;
  }
  stopRecordingAnswer();
  if (state.mediaStream) await analyzeCurrentFrame();

  try {
    const res = await apiFetch("/api/interview/submit-answer", {
      method: "POST",
      body: JSON.stringify({
        session_id: session.session_id,
        question_id: q.question_id,
        answer_text: answerText,
        duration_seconds: state.interviewSeconds,
        camera_metrics: state.latestCameraMetrics || {},
      }),
    });
    if (state.interviewTimer) clearInterval(state.interviewTimer);

    const card = document.getElementById("interviewFeedbackCard");
    card.classList.remove("hidden");
    card.innerHTML = `
      <strong>Score: ${res.overall_score}%</strong>
      <div class="pillars-wrap" style="margin-top:8px">
        <span class="chip">Relevance: ${res.rubric.relevance_and_depth}%</span>
        <span class="chip">Structure/STAR: ${res.rubric.structure_and_star}%</span>
        <span class="chip">Clarity: ${res.rubric.communication_clarity}%</span>
        <span class="chip">Camera Presence: ${res.rubric.camera_presence}%</span>
      </div>
      <p style="margin:6px 0 0">${escapeHtml(res.feedback)}</p>
    `;

    if (state.interviewIndex < session.questions.length - 1) {
      document.getElementById("nextInterviewQuestionBtn").classList.remove("hidden");
    }
    loadDashboard();
  } catch (err) {
    alert(err.message);
  }
}

async function showInterviewReport() {
  if (!state.interviewSession) return;
  stopRecordingAnswer();
  if (state.interviewTimer) clearInterval(state.interviewTimer);

  try {
    const report = await apiFetch(`/api/interview/sessions/${encodeURIComponent(state.interviewSession.session_id)}`);
    document.getElementById("interviewActive").classList.add("hidden");
    const card = document.getElementById("interviewReportCard");
    card.classList.remove("hidden");
    card.innerHTML = `
      <div class="card-header">
        <div>
          <h3>Mock Interview Report</h3>
          <p class="muted">${escapeHtml(report.candidate_name)} · ${escapeHtml(report.domain)} (${escapeHtml(report.difficulty)})</p>
        </div>
        <span class="badge badge-success">${report.average_score}% · ${escapeHtml(report.readiness_band)}</span>
      </div>
      <div class="stack-list">
        ${report.answers
          .map(
            (a) => `
          <div class="quiz-card">
            <div class="card-header">
              <strong>${escapeHtml(a.round)}</strong>
              <span class="badge badge-accent">${a.overall_score}%</span>
            </div>
            <p class="muted">${escapeHtml(a.prompt)}</p>
            <p>${escapeHtml(a.feedback)}</p>
          </div>
        `
          )
          .join("")}
      </div>
      <div class="actions-bar">
        <button id="restartInterviewBtn" class="btn btn-primary">Start New Mock Interview</button>
      </div>
    `;
    document.getElementById("restartInterviewBtn").onclick = () => {
      card.classList.add("hidden");
      document.getElementById("interviewSetup").classList.remove("hidden");
    };
  } catch (err) {
    alert(err.message);
  }
}

/* ---------------- Module 3: Daily Quiz ---------------- */

async function loadDailyQuiz() {
  try {
    const data = await apiFetch(`/api/daily-quiz?domain=${encodeURIComponent(state.currentDomain)}`);
    document.getElementById("dailyDateBadge").textContent = `${data.quiz_date} · Streak: ${data.streak}`;
    const container = document.getElementById("dailyQuizContainer");
    container.innerHTML = data.questions
      .map(
        (q, idx) => `
      <div class="quiz-card" data-qid="${escapeHtml(q.id)}">
        <div class="card-header">
          <strong>Q${idx + 1}. ${escapeHtml(q.category.replace("_", " ").toUpperCase())}</strong>
          <span class="badge badge-neutral">${escapeHtml(q.difficulty)}</span>
        </div>
        <p>${escapeHtml(q.prompt)}</p>
        <div class="options-list">
          ${q.options
            .map(
              (opt, optIdx) => `
            <label class="option-label">
              <input type="radio" name="daily_${escapeHtml(q.id)}" value="${optIdx}" />
              <span>${escapeHtml(opt)}</span>
            </label>
          `
            )
            .join("")}
        </div>
      </div>
    `
      )
      .join("");

    const resultBox = document.getElementById("dailyQuizResult");
    if (data.completed && data.previous_result) {
      renderDailyQuizResult(data.previous_result);
    } else {
      resultBox.classList.add("hidden");
    }
  } catch (err) {
    console.error(err);
  }
}

function renderDailyQuizResult(res) {
  const box = document.getElementById("dailyQuizResult");
  box.classList.remove("hidden");
  box.innerHTML = `
    <strong>Daily Score: ${res.score}% (${res.correct_count}/${res.total_count}) · +${res.xp_earned} XP</strong>
    <div class="stack-list" style="margin-top:10px">
      ${res.details
        .map(
          (d, i) => `
        <div>
          <span class="badge ${d.is_correct ? "badge-success" : "badge-danger"}">Q${i + 1}: ${d.is_correct ? "Correct" : "Review"}</span>
          <p class="muted" style="margin:4px 0 0">${escapeHtml(d.explanation)}</p>
        </div>
      `
        )
        .join("")}
    </div>
  `;
}

async function submitDailyQuizUI() {
  const answers = {};
  document.querySelectorAll("#dailyQuizContainer .quiz-card").forEach((card) => {
    const qid = card.dataset.qid;
    const checked = card.querySelector("input[type='radio']:checked");
    if (checked) answers[qid] = Number(checked.value);
  });
  if (!Object.keys(answers).length) {
    alert("Select at least one answer before submitting.");
    return;
  }
  try {
    const res = await apiFetch("/api/daily-quiz/submit", {
      method: "POST",
      body: JSON.stringify({ domain: state.currentDomain, answers }),
    });
    renderDailyQuizResult(res);
    loadDashboard();
  } catch (err) {
    alert(err.message);
  }
}

/* ---------------- Module 4: Aptitude Trainer ---------------- */

async function loadAptitude() {
  const category = document.getElementById("aptitudeCategorySelect").value;
  try {
    const data = await apiFetch(
      `/api/aptitude/questions?domain=${encodeURIComponent(state.currentDomain)}&category=${encodeURIComponent(category)}`
    );
    const container = document.getElementById("aptitudeContainer");
    container.innerHTML = data.questions
      .map(
        (q, idx) => `
      <div class="quiz-card" data-qid="${escapeHtml(q.id)}">
        <div class="card-header">
          <strong>Q${idx + 1}. ${escapeHtml(q.category.replace("_", " ").toUpperCase())}</strong>
          <span class="badge badge-accent">${escapeHtml(q.difficulty)}</span>
        </div>
        <p>${escapeHtml(q.prompt)}</p>
        <div class="options-list">
          ${q.options
            .map(
              (opt, optIdx) => `
            <label class="option-label">
              <input type="radio" name="apt_${escapeHtml(q.id)}" value="${optIdx}" />
              <span>${escapeHtml(opt)}</span>
            </label>
          `
            )
            .join("")}
        </div>
      </div>
    `
      )
      .join("");
    document.getElementById("aptitudeResult").classList.add("hidden");

    if (state.aptitudeTimer) clearInterval(state.aptitudeTimer);
    state.aptitudeSeconds = 0;
    document.getElementById("aptitudeTimer").textContent = "00:00";
    state.aptitudeTimer = setInterval(() => {
      state.aptitudeSeconds += 1;
      document.getElementById("aptitudeTimer").textContent = formatTime(state.aptitudeSeconds);
    }, 1000);
  } catch (err) {
    console.error(err);
  }
}

async function submitAptitudeUI() {
  const answers = {};
  document.querySelectorAll("#aptitudeContainer .quiz-card").forEach((card) => {
    const qid = card.dataset.qid;
    const checked = card.querySelector("input[type='radio']:checked");
    if (checked) answers[qid] = Number(checked.value);
  });
  if (!Object.keys(answers).length) {
    alert("Answer at least one aptitude question first.");
    return;
  }
  try {
    const res = await apiFetch("/api/aptitude/submit", {
      method: "POST",
      body: JSON.stringify({
        domain: state.currentDomain,
        answers,
        time_spent_seconds: state.aptitudeSeconds,
      }),
    });
    if (state.aptitudeTimer) clearInterval(state.aptitudeTimer);
    const box = document.getElementById("aptitudeResult");
    box.classList.remove("hidden");
    box.innerHTML = `
      <strong>Score: ${res.score}% (${res.correct_count}/${res.total_count}) · Pacing: ${escapeHtml(res.pacing_rating)}</strong>
      <div class="pillars-wrap" style="margin-top:8px">
        ${Object.entries(res.category_breakdown)
          .map(([k, v]) => `<span class="chip">${escapeHtml(k.replace("_", " "))}: ${v}%</span>`)
          .join("")}
      </div>
      <div class="stack-list">
        ${res.results
          .map(
            (r, i) => `
          <div>
            <span class="badge ${r.is_correct ? "badge-success" : "badge-danger"}">Q${i + 1}</span>
            <span class="muted">${escapeHtml(r.explanation)}</span>
          </div>
        `
          )
          .join("")}
      </div>
    `;
    loadDashboard();
  } catch (err) {
    alert(err.message);
  }
}

/* ---------------- Module 5: Technical Lab ---------------- */

async function loadTechnical() {
  try {
    const data = await apiFetch(`/api/technical/challenges?domain=${encodeURIComponent(state.currentDomain)}`);
    const container = document.getElementById("technicalContainer");
    container.innerHTML = data.challenges
      .map(
        (c) => `
      <div class="quiz-card" id="tech_card_${escapeHtml(c.id)}">
        <div class="card-header">
          <strong>${escapeHtml(c.topic)}</strong>
          <span class="badge badge-accent">${escapeHtml(c.type.replace("_", " "))} · ${escapeHtml(c.difficulty)}</span>
        </div>
        <p>${escapeHtml(c.prompt)}</p>
        ${
          c.type === "mcq"
            ? `<div class="options-list">
                ${c.options
                  .map(
                    (opt, idx) => `
                  <label class="option-label">
                    <input type="radio" name="tech_${escapeHtml(c.id)}" value="${idx}" />
                    <span>${escapeHtml(opt)}</span>
                  </label>
                `
                  )
                  .join("")}
              </div>`
            : `<textarea id="tech_input_${escapeHtml(c.id)}" rows="4" placeholder="Explain architecture, mechanisms, edge cases, and tradeoffs..."></textarea>`
        }
        <div class="actions-bar">
          <button class="btn btn-primary btn-sm" onclick="evaluateTechnicalItem('${escapeHtml(c.id)}', '${escapeHtml(c.type)}')">Evaluate Answer</button>
        </div>
        <div id="tech_fb_${escapeHtml(c.id)}" class="feedback-card hidden"></div>
      </div>
    `
      )
      .join("");
  } catch (err) {
    console.error(err);
  }
}

window.evaluateTechnicalItem = async function (challengeId, type) {
  const payload = { challenge_id: challengeId };
  if (type === "mcq") {
    const checked = document.querySelector(`input[name="tech_${challengeId}"]:checked`);
    if (!checked) {
      alert("Select an option first.");
      return;
    }
    payload.selected_index = Number(checked.value);
  } else {
    const txt = document.getElementById(`tech_input_${challengeId}`).value.trim();
    if (!txt) {
      alert("Write your technical explanation first.");
      return;
    }
    payload.answer_text = txt;
  }

  try {
    const res = await apiFetch("/api/technical/evaluate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    const fb = document.getElementById(`tech_fb_${challengeId}`);
    fb.classList.remove("hidden");
    fb.innerHTML = `
      <strong>Score: ${res.score}%</strong> — ${escapeHtml(res.feedback)}
      <div class="pillars-wrap" style="margin-top:8px">
        ${(res.matched_concepts || []).map((k) => `<span class="chip chip-good">✓ ${escapeHtml(k)}</span>`).join("")}
        ${(res.missing_concepts || []).map((k) => `<span class="chip chip-miss">Missing: ${escapeHtml(k)}</span>`).join("")}
      </div>
      <p class="muted" style="margin:8px 0 0"><strong>Reference Answer:</strong> ${escapeHtml(res.sample_answer)}</p>
    `;
    loadDashboard();
  } catch (err) {
    alert(err.message);
  }
};

/* ---------------- Module 6: Soft Skills & STAR ---------------- */

async function loadSoftSkills() {
  try {
    const data = await apiFetch(`/api/soft-skills/scenarios?domain=${encodeURIComponent(state.currentDomain)}`);
    const container = document.getElementById("softSkillsContainer");
    container.innerHTML = data.scenarios
      .map(
        (s) => `
      <div class="quiz-card">
        <div class="card-header">
          <strong>${escapeHtml(s.focus_area)}</strong>
          <span class="badge badge-accent">STAR Behavioral</span>
        </div>
        <p>${escapeHtml(s.prompt)}</p>
        <p class="muted"><em>Coaching Guide:</em> ${escapeHtml(s.star_guidance)}</p>
        <textarea id="soft_input_${escapeHtml(s.id)}" rows="4" placeholder="Structure your story using Situation, Task, Action, and measurable Result..."></textarea>
        <div class="actions-bar">
          <button class="btn btn-primary btn-sm" onclick="evaluateSoftSkillItem('${escapeHtml(s.id)}')">Analyze STAR &amp; Clarity</button>
        </div>
        <div id="soft_fb_${escapeHtml(s.id)}" class="feedback-card hidden"></div>
      </div>
    `
      )
      .join("");
  } catch (err) {
    console.error(err);
  }
}

window.evaluateSoftSkillItem = async function (scenarioId) {
  const txt = document.getElementById(`soft_input_${scenarioId}`).value.trim();
  if (!txt) {
    alert("Write your behavioral response first.");
    return;
  }
  try {
    const res = await apiFetch("/api/soft-skills/evaluate", {
      method: "POST",
      body: JSON.stringify({ scenario_id: scenarioId, answer_text: txt, duration_seconds: 60 }),
    });
    const comm = res.communication;
    const fb = document.getElementById(`soft_fb_${scenarioId}`);
    fb.classList.remove("hidden");
    fb.innerHTML = `
      <strong>Overall Score: ${res.score}%</strong> · Clarity ${comm.clarity_score}% · Fillers: ${comm.filler_count}
      <div class="star-grid">
        ${Object.entries(comm.star_components)
          .map(
            ([k, ok]) =>
              `<div class="star-pill ${ok ? "chip-good" : "chip-miss"}">${k.toUpperCase()}: ${ok ? "Present" : "Add"}</div>`
          )
          .join("")}
      </div>
      <ul style="margin:6px 0 0; padding-left:18px">
        ${(res.coaching_tips || []).map((t) => `<li>${escapeHtml(t)}</li>`).join("")}
      </ul>
    `;
    loadDashboard();
  } catch (err) {
    alert(err.message);
  }
};

/* ---------------- Bootstrap Event Listeners ---------------- */

document.addEventListener("DOMContentLoaded", async () => {
  try {
    const me = await apiFetch("/api/auth/me");
    if (me.user && me.user.preferred_domain) {
      state.currentDomain = me.user.preferred_domain;
    }
  } catch (err) {
    return;
  }

  await loadDomains();
  await loadDashboard();

  const logoutBtn = document.getElementById("logoutBtn");
  if (logoutBtn) {
    logoutBtn.addEventListener("click", async () => {
      await fetch("/api/auth/logout", { method: "POST" });
      window.location.href = "/login";
    });
  }

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.getElementById("domainSelect").addEventListener("change", (e) => {
    state.currentDomain = e.target.value;
    updateDomainMetadataUI();
    const activeTab = document.querySelector(".nav-item.active")?.dataset.tab || "dashboard";
    switchTab(activeTab);
    loadDashboard();
  });

  document.getElementById("refreshDashBtn").addEventListener("click", loadDashboard);
  document.getElementById("startCamBtn").addEventListener("click", enableWebcam);
  document.getElementById("stopCamBtn").addEventListener("click", stopWebcam);
  document.getElementById("analyzeFrameBtn").addEventListener("click", analyzeCurrentFrame);
  document.getElementById("speechToggleBtn").addEventListener("click", toggleVoiceToText);

  document.getElementById("startInterviewBtn").addEventListener("click", launchInterview);
  document.getElementById("submitInterviewAnswerBtn").addEventListener("click", submitCurrentInterviewAnswer);
  document.getElementById("nextInterviewQuestionBtn").addEventListener("click", () => {
    state.interviewIndex += 1;
    renderCurrentInterviewQuestion();
  });
  document.getElementById("finishInterviewBtn").addEventListener("click", showInterviewReport);

  document.getElementById("submitDailyQuizBtn").addEventListener("click", submitDailyQuizUI);
  document.getElementById("aptitudeCategorySelect").addEventListener("change", loadAptitude);
  document.getElementById("submitAptitudeBtn").addEventListener("click", submitAptitudeUI);
});
