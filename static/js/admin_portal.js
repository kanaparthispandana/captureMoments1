/**
 * Admin Login & Platform Governance Controller
 */
const AdminPortal = (() => {
  function switchTab(tabName) {
    document.querySelectorAll(".adm-tab").forEach((el) => el.classList.add("d-none"));
    document.getElementById(`tab-${tabName}`)?.classList.remove("d-none");
    document.querySelectorAll(".cm-sidebar-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
  }

  async function init() {
    const root = document.getElementById("adminRoot");
    if (!root) return;

    setupAdminLogin();
    const user = await CM.syncSession();
    const loginOnly = root.dataset.loginOnly === "true";

    if (!user || user.role !== "admin" || loginOnly) {
      if (user && user.role === "admin" && loginOnly) {
        window.location.href = "/admin/dashboard";
        return;
      }
      document.getElementById("adminLoginSection").classList.remove("d-none");
      return;
    }

    document.getElementById("adminPortalWrap").classList.remove("d-none");
    document.getElementById("admSidebarName").textContent = user.full_name;
    document.querySelectorAll(".cm-sidebar-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    await reloadAll();
    setupFiltersAndSettings();
    const tab = root.dataset.initialTab === "login" ? "overview" : root.dataset.initialTab;
    switchTab(tab || "overview");
  }

  function setupAdminLogin() {
    document.getElementById("fillDemoAdminBtn")?.addEventListener("click", () => {
      document.getElementById("admEmail").value = "admin@capturemoments.ai";
      document.getElementById("admPassword").value = "Admin@Capture2026!";
    });

    document.getElementById("adminLoginForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("adminLoginErr");
      errBox.classList.add("d-none");
      try {
        const res = await CM.api("/api/auth/admin/login", {
          method: "POST",
          body: {
            email: document.getElementById("admEmail").value.trim(),
            password: document.getElementById("admPassword").value,
          },
        });
        CM.setSession(res.token, res.user);
        CM.toast("Admin login successful.", "success");
        window.location.href = "/admin/dashboard";
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("d-none");
      }
    });
  }

  async function reloadAll() {
    await Promise.all([
      loadDashboard(),
      loadPhotographers(),
      loadCustomers(),
      loadBookings(),
      loadReviews(),
      loadServices(),
      loadReports(),
      loadSettings(),
    ]);
  }

  async function loadDashboard() {
    const res = await CM.api("/api/admin/dashboard");
    const k = res.kpis;
    document.getElementById("admKpis").innerHTML = `
      <div class="cm-stat-box"><div class="cm-stat-value">${k.total_customers}</div><div class="cm-stat-label">Total Customers</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${k.total_photographers}</div><div class="cm-stat-label">Total Photographers (${k.pending_photographers} pending)</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${k.total_bookings}</div><div class="cm-stat-label">Total Bookings (${k.completed_bookings} completed, ${k.cancelled_bookings} cancelled)</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${CM.formatINR(k.completed_revenue)}</div><div class="cm-stat-label">Completed Revenue (Pipeline: ${CM.formatINR(k.pipeline_revenue)})</div></div>
    `;

    const recent = res.recent_bookings || [];
    document.getElementById("admRecentBookings").innerHTML = recent.length
      ? renderAdminBookingRows(recent)
      : `<div class="cm-empty">No bookings recorded yet.</div>`;
  }

  function renderAdminBookingRows(items) {
    return `
      <div class="cm-table-wrap">
        <table class="cm-table">
          <thead><tr><th>ID</th><th>Customer</th><th>Photographer</th><th>Category &amp; Date</th><th>Amount</th><th>Status</th></tr></thead>
          <tbody>
            ${items
              .map(
                (b) => `
              <tr>
                <td class="small">${CM.escapeHtml(b.booking_id)}</td>
                <td>${CM.escapeHtml(b.customer_name)}</td>
                <td>${CM.escapeHtml(b.photographer_name)}</td>
                <td>${CM.escapeHtml(b.category)}<div class="small text-secondary">${CM.escapeHtml(b.event_date)} ${CM.escapeHtml(b.event_time)}</div></td>
                <td><strong>${CM.formatINR(b.price)}</strong></td>
                <td><span class="status-badge status-${CM.escapeHtml(b.status)}">${CM.escapeHtml(b.status)}</span></td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  async function loadPhotographers() {
    const filter = document.getElementById("admPhFilter")?.value || "all";
    const res = await CM.api(`/api/admin/photographers?status=${encodeURIComponent(filter)}`);
    const items = res.photographers || [];
    document.getElementById("admPhotographersTable").innerHTML = items.length
      ? `
      <div class="cm-table-wrap">
        <table class="cm-table">
          <thead><tr><th>Studio</th><th>City &amp; Categories</th><th>Verification</th><th>Account</th><th>Actions</th></tr></thead>
          <tbody>
            ${items
              .map(
                (p) => `
              <tr>
                <td><strong>${CM.escapeHtml(p.full_name)}</strong><div class="small text-secondary">${CM.escapeHtml(p.email)}</div></td>
                <td>${CM.escapeHtml(p.city)}<div class="small text-secondary">${CM.escapeHtml((p.categories || []).join(", "))}</div></td>
                <td><span class="status-badge status-${CM.escapeHtml(p.verification_status)}">${CM.escapeHtml(p.verification_status)}</span></td>
                <td><span class="status-badge status-${CM.escapeHtml(p.account_status)}">${CM.escapeHtml(p.account_status)}</span></td>
                <td>
                  <div class="d-flex flex-wrap gap-1">
                    ${
                      p.verification_status !== "approved"
                        ? `<button class="btn-cm btn-cm-primary btn-cm-sm" onclick="AdminPortal.verifyPh('${CM.escapeHtml(p.photographer_id)}','approved')">Approve</button>`
                        : ""
                    }
                    ${
                      p.verification_status !== "rejected"
                        ? `<button class="btn-cm btn-cm-danger btn-cm-sm" onclick="AdminPortal.verifyPh('${CM.escapeHtml(p.photographer_id)}','rejected')">Reject</button>`
                        : ""
                    }
                    <button class="btn-cm btn-cm-outline btn-cm-sm" onclick="AdminPortal.toggleFeatured('${CM.escapeHtml(p.photographer_id)}', ${!p.featured})">${p.featured ? "Unfeature" : "Feature"}</button>
                    <button class="btn-cm btn-cm-outline btn-cm-sm" onclick="AdminPortal.toggleUser('${CM.escapeHtml(p.user_id)}','${p.account_status === "active" ? "suspended" : "active"}')">${p.account_status === "active" ? "Suspend" : "Activate"}</button>
                  </div>
                </td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `
      : `<div class="cm-empty">No photographers match this filter.</div>`;
  }

  async function verifyPh(pid, status) {
    let reason = "";
    if (status === "rejected") {
      reason = prompt("Optional rejection reason:") || "Incomplete portfolio or credentials";
    }
    await CM.api(`/api/admin/photographers/${encodeURIComponent(pid)}/verify`, {
      method: "PATCH",
      body: { verification_status: status, reason },
    });
    CM.toast(`Photographer ${status}.`, "success");
    await reloadAll();
  }

  async function toggleFeatured(pid, featured) {
    await CM.api(`/api/admin/photographers/${encodeURIComponent(pid)}/featured`, {
      method: "PATCH",
      body: { featured },
    });
    CM.toast("Featured flag updated.", "success");
    await loadPhotographers();
  }

  async function loadCustomers() {
    const res = await CM.api("/api/admin/customers");
    const items = res.customers || [];
    document.getElementById("admCustomersTable").innerHTML = items.length
      ? `
      <div class="cm-table-wrap">
        <table class="cm-table">
          <thead><tr><th>Customer</th><th>City</th><th>Bookings</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            ${items
              .map(
                (c) => `
              <tr>
                <td><strong>${CM.escapeHtml(c.full_name)}</strong><div class="small text-secondary">${CM.escapeHtml(c.email)}</div></td>
                <td>${CM.escapeHtml(c.city || "-")}</td>
                <td>${c.booking_count || 0}</td>
                <td><span class="status-badge status-${CM.escapeHtml(c.status)}">${CM.escapeHtml(c.status)}</span></td>
                <td>
                  <button class="btn-cm btn-cm-outline btn-cm-sm" onclick="AdminPortal.toggleUser('${CM.escapeHtml(c.user_id)}','${c.status === "active" ? "suspended" : "active"}')">${c.status === "active" ? "Suspend" : "Activate"}</button>
                </td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `
      : `<div class="cm-empty">No registered customers yet.</div>`;
  }

  async function toggleUser(uid, status) {
    await CM.api(`/api/admin/users/${encodeURIComponent(uid)}/status`, {
      method: "PATCH",
      body: { status },
    });
    CM.toast(`Account set to ${status}.`, "success");
    await reloadAll();
  }

  async function loadBookings() {
    const status = document.getElementById("admBkFilter")?.value || "all";
    const res = await CM.api(`/api/admin/bookings?status=${encodeURIComponent(status)}`);
    const items = res.bookings || [];
    document.getElementById("admBookingsTable").innerHTML = items.length
      ? renderAdminBookingRows(items)
      : `<div class="cm-empty">No bookings found.</div>`;
  }

  async function loadReviews() {
    const res = await CM.api("/api/admin/reviews");
    const items = res.reviews || [];
    document.getElementById("admReviewsTable").innerHTML = items.length
      ? `
      <div class="cm-table-wrap">
        <table class="cm-table">
          <thead><tr><th>Customer</th><th>Rating</th><th>Comment</th><th>AI Sentiment</th><th>Action</th></tr></thead>
          <tbody>
            ${items
              .map(
                (r) => `
              <tr>
                <td><strong>${CM.escapeHtml(r.customer_name)}</strong><div class="small text-secondary">${CM.escapeHtml(r.category)}</div></td>
                <td class="text-warning fw-bold">${r.rating}/5 ★</td>
                <td class="small">${CM.escapeHtml(r.comment)}</td>
                <td><span class="cm-chip">${CM.escapeHtml((r.sentiment && r.sentiment.sentiment) || "Positive")}</span></td>
                <td><button class="btn-cm btn-cm-danger btn-cm-sm" onclick="AdminPortal.deleteReview('${CM.escapeHtml(r.photographer_id)}','${CM.escapeHtml(r.review_id)}')">Remove</button></td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `
      : `<div class="cm-empty">No reviews available.</div>`;
  }

  async function deleteReview(pid, rid) {
    await CM.api(`/api/admin/reviews/${encodeURIComponent(pid)}/${encodeURIComponent(rid)}`, {
      method: "DELETE",
    });
    CM.toast("Review deleted and rating recalculated.", "success");
    await reloadAll();
  }

  async function loadServices() {
    const res = await CM.api("/api/admin/services");
    const items = res.services || [];
    document.getElementById("admServicesTable").innerHTML = items.length
      ? `
      <div class="cm-table-wrap">
        <table class="cm-table">
          <thead><tr><th>Studio</th><th>Package Title</th><th>Category</th><th>Duration</th><th>Price</th></tr></thead>
          <tbody>
            ${items
              .map(
                (s) => `
              <tr>
                <td><strong>${CM.escapeHtml(s.photographer_name)}</strong></td>
                <td>${CM.escapeHtml(s.title)}</td>
                <td><span class="cm-chip">${CM.escapeHtml(s.category)}</span></td>
                <td>${s.duration_hours} hrs</td>
                <td><strong>${CM.formatINR(s.price)}</strong></td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `
      : `<div class="cm-empty">No services configured yet.</div>`;
  }

  async function loadReports() {
    const res = await CM.api("/api/admin/reports");
    const cats = Object.entries(res.revenue_by_category || {});
    const sentiments = Object.entries(res.sentiment_summary || {});
    document.getElementById("admReportsPanel").innerHTML = `
      <div class="cm-stats-grid mb-4">
        <div class="cm-stat-box"><div class="cm-stat-value">${CM.formatINR(res.total_completed_revenue)}</div><div class="cm-stat-label">Completed GMV</div></div>
        <div class="cm-stat-box"><div class="cm-stat-value">${CM.formatINR(res.estimated_platform_commission)}</div><div class="cm-stat-label">Estimated Commission</div></div>
        <div class="cm-stat-box"><div class="cm-stat-value">${res.conversion_rate_pct}%</div><div class="cm-stat-label">Booking Confirmation Rate</div></div>
        <div class="cm-stat-box"><div class="cm-stat-value">${(res.top_photographers || []).length}</div><div class="cm-stat-label">Ranked Top Studios</div></div>
      </div>
      <div class="row g-4">
        <div class="col-md-6">
          <div class="cm-card p-4 h-100">
            <h5 class="fw-bold mb-3">Revenue by Category</h5>
            ${cats.length ? cats.map(([k, v]) => `<div class="d-flex justify-content-between py-2 border-bottom"><span>${CM.escapeHtml(k)}</span><strong>${CM.formatINR(v)}</strong></div>`).join("") : `<div class="text-secondary small">No confirmed revenue yet.</div>`}
          </div>
        </div>
        <div class="col-md-6">
          <div class="cm-card p-4 h-100">
            <h5 class="fw-bold mb-3">AI Review Sentiment Summary</h5>
            ${sentiments.length ? sentiments.map(([k, v]) => `<div class="d-flex justify-content-between py-2 border-bottom"><span>${CM.escapeHtml(k)}</span><strong>${v} reviews</strong></div>`).join("") : `<div class="text-secondary small">No reviews analyzed yet.</div>`}
          </div>
        </div>
      </div>
    `;
  }

  async function loadSettings() {
    const res = await CM.api("/api/admin/settings");
    const s = res.settings;
    document.getElementById("setPlatformName").value = s.platform_name || "";
    document.getElementById("setSupportEmail").value = s.support_email || "";
    document.getElementById("setCommission").value = s.platform_commission_pct || 10;
    document.getElementById("setCurrency").value = s.currency_symbol || "₹";
    document.getElementById("setCategories").value = (s.categories || []).join(", ");
    document.getElementById("setAutoApprove").checked = Boolean(s.auto_approve_photographers);
    document.getElementById("setAiEnabled").checked = Boolean(s.ai_recommendations_enabled);
    document.getElementById("setSnsEnabled").checked = Boolean(s.sns_notifications_enabled);
  }

  function setupFiltersAndSettings() {
    document.getElementById("admPhFilter")?.addEventListener("change", loadPhotographers);
    document.getElementById("admBkFilter")?.addEventListener("change", loadBookings);
    document.getElementById("admSettingsForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const categories = document
        .getElementById("setCategories")
        .value.split(",")
        .map((c) => c.trim())
        .filter(Boolean);
      await CM.api("/api/admin/settings", {
        method: "PUT",
        body: {
          platform_name: document.getElementById("setPlatformName").value.trim(),
          support_email: document.getElementById("setSupportEmail").value.trim(),
          platform_commission_pct: Number(document.getElementById("setCommission").value),
          currency_symbol: document.getElementById("setCurrency").value.trim(),
          categories,
          auto_approve_photographers: document.getElementById("setAutoApprove").checked,
          ai_recommendations_enabled: document.getElementById("setAiEnabled").checked,
          sns_notifications_enabled: document.getElementById("setSnsEnabled").checked,
        },
      });
      CM.toast("System settings saved.", "success");
    });
  }

  document.addEventListener("DOMContentLoaded", init);
  return { switchTab, verifyPh, toggleFeatured, toggleUser, deleteReview };
})();
