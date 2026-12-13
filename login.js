/* PrepVision AI — Authentication Page Controller */

function showAuthError(message) {
  const box = document.getElementById("authErrorBox");
  if (!message) {
    box.classList.add("hidden");
    box.textContent = "";
    return;
  }
  box.textContent = message;
  box.classList.remove("hidden");
}

function setAuthMode(mode) {
  const isLogin = mode === "login";
  document.getElementById("tabLoginBtn").classList.toggle("active", isLogin);
  document.getElementById("tabRegisterBtn").classList.toggle("active", !isLogin);
  document.getElementById("loginForm").classList.toggle("hidden", !isLogin);
  document.getElementById("registerForm").classList.toggle("hidden", isLogin);
  showAuthError("");
}

async function populateDomains() {
  try {
    const res = await fetch("/api/domains");
    const data = await res.json();
    const sel = document.getElementById("regDomain");
    sel.innerHTML = (data.domains || [])
      .map((d) => `<option value="${d.id}">${d.name}</option>`)
      .join("");
  } catch (err) {
    console.error("Failed to load domains:", err);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  populateDomains();

  document.getElementById("tabLoginBtn").addEventListener("click", () => setAuthMode("login"));
  document.getElementById("tabRegisterBtn").addEventListener("click", () => setAuthMode("register"));

  document.getElementById("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    showAuthError("");
    const email = document.getElementById("loginEmail").value.trim();
    const password = document.getElementById("loginPassword").value;
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        showAuthError(data.error || "Sign in failed.");
        return;
      }
      window.location.href = "/";
    } catch (err) {
      showAuthError("Unable to reach server. Please try again.");
    }
  });

  document.getElementById("registerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    showAuthError("");
    const full_name = document.getElementById("regName").value.trim();
    const email = document.getElementById("regEmail").value.trim();
    const password = document.getElementById("regPassword").value;
    const preferred_domain = document.getElementById("regDomain").value || "software_engineering";
    try {
      const res = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name, email, password, preferred_domain }),
      });
      const data = await res.json();
      if (!res.ok) {
        showAuthError(data.error || "Account creation failed.");
        return;
      }
      window.location.href = "/";
    } catch (err) {
      showAuthError("Unable to reach server. Please try again.");
    }
  });
});
