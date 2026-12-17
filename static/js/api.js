/**
 * CaptureMoments REST API Client, Auth Session Manager, Modals & Toasts
 */
const CM = (() => {
  const TOKEN_KEY = "cm_auth_token";
  const USER_KEY = "cm_auth_user";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY) || "";
  }

  function getUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function setSession(token, user) {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  function clearSession() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }

  function formatINR(amount) {
    const num = Number(amount || 0);
    return "₹" + num.toLocaleString("en-IN");
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function toast(message, type = "info") {
    let stack = document.getElementById("cmToastStack");
    if (!stack) {
      stack = document.createElement("div");
      stack.id = "cmToastStack";
      stack.className = "cm-toast-stack";
      document.body.appendChild(stack);
    }
    const item = document.createElement("div");
    item.className = `cm-toast ${type}`;
    item.textContent = message;
    stack.appendChild(item);
    setTimeout(() => {
      item.style.opacity = "0";
      setTimeout(() => item.remove(), 250);
    }, 3800);
  }

  function openModal(title, bodyHtml) {
    const backdrop = document.getElementById("cmModalBackdrop");
    const titleEl = document.getElementById("cmModalTitle");
    const bodyEl = document.getElementById("cmModalBody");
    if (!backdrop || !titleEl || !bodyEl) return;
    titleEl.textContent = title;
    bodyEl.innerHTML = bodyHtml;
    backdrop.classList.add("open");
  }

  function closeModal() {
    const backdrop = document.getElementById("cmModalBackdrop");
    if (backdrop) backdrop.classList.remove("open");
  }

  async function api(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    const token = getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    let body = options.body;
    if (body && !(body instanceof FormData) && typeof body === "object") {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }

    const res = await fetch(path, {
      method: options.method || "GET",
      headers,
      body,
      credentials: "same-origin",
    });

    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = data.message || data.error || `Request failed (${res.status})`;
      const err = new Error(msg);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  async function syncSession() {
    if (!getToken()) {
      // Check if server cookie session is active
      try {
        const res = await api("/api/auth/me");
        if (res.user) {
          localStorage.setItem(USER_KEY, JSON.stringify(res.user));
          return res.user;
        }
      } catch {
        return null;
      }
      return null;
    }
    try {
      const res = await api("/api/auth/me");
      if (res.user) {
        localStorage.setItem(USER_KEY, JSON.stringify(res.user));
        return res.user;
      }
    } catch {
      clearSession();
    }
    return null;
  }

  async function logout(redirectTo = "/login") {
    try {
      await api("/api/auth/logout", { method: "POST" });
    } catch {
      // Ignore network errors during logout
    }
    clearSession();
    window.location.href = redirectTo;
  }

  function dashboardPathForRole(role) {
    if (role === "photographer") return "/photographer/dashboard";
    if (role === "admin") return "/admin/dashboard";
    return "/customer/dashboard";
  }

  function renderPhotographerCard(ph, extraBadgeHtml = "") {
    const cover =
      (ph.portfolio && ph.portfolio[0] && ph.portfolio[0].url) ||
      "/static/images/sample-wedding.svg";
    const avatar = ph.profile_image || "/static/images/avatar-default.svg";
    const cats = (ph.categories || []).slice(0, 3);
    return `
      <div class="cm-card cm-card-hover h-100 d-flex flex-column">
        <div class="ph-card-media">
          <img class="cover" src="${escapeHtml(cover)}" alt="${escapeHtml(ph.full_name)}"
               onerror="this.src='/static/images/sample-wedding.svg'">
          <img class="ph-card-avatar" src="${escapeHtml(avatar)}" alt="${escapeHtml(ph.full_name)}"
               onerror="this.src='/static/images/avatar-default.svg'">
          <span class="ph-badge-top">★ ${Number(ph.rating || 0).toFixed(1)} (${ph.review_count || 0})</span>
        </div>
        <div class="cm-card-body d-flex flex-column flex-grow-1">
          <div class="d-flex justify-content-between align-items-start gap-2 mb-1">
            <div>
              <h5 class="mb-0 fw-bold">${escapeHtml(ph.full_name)}</h5>
              <small class="text-secondary">${escapeHtml(ph.city)} • ${ph.experience_years || 0} yrs exp</small>
            </div>
            ${extraBadgeHtml}
          </div>
          <div class="d-flex flex-wrap gap-1 my-2">
            ${cats.map((c) => `<span class="cm-chip">${escapeHtml(c)}</span>`).join("")}
          </div>
          <p class="small text-secondary mb-3 flex-grow-1">${escapeHtml((ph.description || "").slice(0, 110))}${
      (ph.description || "").length > 110 ? "..." : ""
    }</p>
          <div class="d-flex align-items-center justify-content-between pt-2 border-top">
            <div>
              <span class="small text-secondary d-block">Starting at</span>
              <strong>${formatINR(ph.starting_price)}</strong>
            </div>
            <div class="d-flex gap-2">
              <a href="/photographers/${escapeHtml(ph.photographer_id)}" class="btn-cm btn-cm-outline btn-cm-sm">Profile</a>
              <a href="/customer/book?photographer_id=${escapeHtml(ph.photographer_id)}" class="btn-cm btn-cm-primary btn-cm-sm">Book Now</a>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  return {
    api,
    getToken,
    getUser,
    setSession,
    clearSession,
    syncSession,
    logout,
    dashboardPathForRole,
    formatINR,
    escapeHtml,
    toast,
    openModal,
    closeModal,
    renderPhotographerCard,
  };
})();
