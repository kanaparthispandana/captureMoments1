/**
 * Photographer Studio Portal Controller
 */
const PhotographerPortal = (() => {
  let state = {
    profile: null,
    services: [],
    availability: [],
    bookings: [],
    reviews: [],
    stats: {},
    notifications: [],
  };

  function switchTab(tabName) {
    document.querySelectorAll(".ph-tab").forEach((el) => el.classList.add("d-none"));
    document.getElementById(`tab-${tabName}`)?.classList.remove("d-none");
    document.querySelectorAll(".cm-sidebar-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
  }

  async function init() {
    const root = document.getElementById("photographerPortalRoot");
    if (!root) return;

    const user = await CM.syncSession();
    if (!user || user.role !== "photographer") {
      document.getElementById("phAuthGuard").classList.remove("d-none");
      return;
    }

    document.getElementById("phPortalContent").classList.remove("d-none");
    document.getElementById("phSidebarName").textContent = user.full_name;

    document.querySelectorAll(".cm-sidebar-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    await reloadAll();
    setupForms();
    switchTab(root.dataset.initialTab || "overview");
    if (root.dataset.bookingId) {
      viewBooking(root.dataset.bookingId);
    }
  }

  async function reloadAll() {
    const [meRes, bkRes, notifRes] = await Promise.all([
      CM.api("/api/photographers/me"),
      CM.api("/api/bookings"),
      CM.api("/api/notifications"),
    ]);

    state.profile = meRes.photographer;
    state.services = meRes.services || [];
    state.availability = meRes.availability || [];
    state.reviews = meRes.reviews || [];
    state.stats = meRes.stats || {};
    state.bookings = bkRes.bookings || [];
    state.notifications = notifRes.notifications || [];

    const badge = document.getElementById("phNotifBadge");
    if (badge) {
      badge.textContent = notifRes.unread_count || 0;
      badge.classList.toggle("d-none", !notifRes.unread_count);
    }

    const banner = document.getElementById("phVerificationBanner");
    if (state.profile.verification_status === "pending") {
      banner.className = "alert alert-warning mb-4";
      banner.textContent = "Your studio profile is currently Pending Verification by Admin. You can set up your portfolio, services, and calendar meanwhile.";
      banner.classList.remove("d-none");
    } else if (state.profile.verification_status === "rejected") {
      banner.className = "alert alert-danger mb-4";
      banner.textContent = `Verification Rejected: ${state.profile.rejection_reason || "Please update your profile details."}`;
      banner.classList.remove("d-none");
    } else {
      banner.classList.add("d-none");
    }

    const pubLink = document.getElementById("phPublicProfileLink");
    if (pubLink) pubLink.href = `/photographers/${state.profile.photographer_id}`;

    renderOverview();
    renderRequests();
    renderAvailability();
    renderServices();
    renderPortfolio();
    renderEarnings();
    renderNotifications();
    hydrateProfileForm();
  }

  function renderOverview() {
    const s = state.stats;
    document.getElementById("phKpis").innerHTML = `
      <div class="cm-stat-box"><div class="cm-stat-value">${s.pending_requests || 0}</div><div class="cm-stat-label">Pending Requests</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${s.confirmed_bookings || 0}</div><div class="cm-stat-label">Confirmed Shoots</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${Number(state.profile.rating || 0).toFixed(1)}★</div><div class="cm-stat-label">Rating (${state.profile.review_count || 0} reviews)</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${CM.formatINR(s.completed_revenue || 0)}</div><div class="cm-stat-label">Completed Earnings</div></div>
    `;
    document.getElementById("phOverviewRequests").innerHTML = renderBookingsTable(state.bookings.slice(0, 5));
  }

  function renderBookingsTable(items) {
    if (!items.length) return `<div class="cm-empty">No booking requests yet.</div>`;
    return `
      <div class="cm-table-wrap">
        <table class="cm-table">
          <thead>
            <tr><th>Customer</th><th>Event &amp; Package</th><th>Date &amp; Time</th><th>Amount</th><th>Status</th><th>Actions</th></tr>
          </thead>
          <tbody>
            ${items
              .map(
                (b) => `
              <tr>
                <td><strong>${CM.escapeHtml(b.customer_name)}</strong><div class="small text-secondary">${CM.escapeHtml(b.location)}</div></td>
                <td>${CM.escapeHtml(b.category)}<div class="small text-secondary">${CM.escapeHtml(b.service_title || "")}</div></td>
                <td>${CM.escapeHtml(b.event_date)}<br><small class="text-secondary">${CM.escapeHtml(b.event_time)}</small></td>
                <td><strong>${CM.formatINR(b.price)}</strong></td>
                <td><span class="status-badge status-${CM.escapeHtml(b.status)}">${CM.escapeHtml(b.status)}</span></td>
                <td>
                  <div class="d-flex flex-wrap gap-1">
                    ${b.status === "Pending" ? `<button class="btn-cm btn-cm-primary btn-cm-sm" onclick="PhotographerPortal.updateBooking('${CM.escapeHtml(b.booking_id)}','Accepted')">Accept</button>` : ""}
                    ${b.status === "Pending" ? `<button class="btn-cm btn-cm-danger btn-cm-sm" onclick="PhotographerPortal.updateBooking('${CM.escapeHtml(b.booking_id)}','Rejected')">Reject</button>` : ""}
                    ${b.status === "Accepted" ? `<button class="btn-cm btn-cm-dark btn-cm-sm" onclick="PhotographerPortal.updateBooking('${CM.escapeHtml(b.booking_id)}','Confirmed')">Confirm</button>` : ""}
                    ${b.status === "Confirmed" ? `<button class="btn-cm btn-cm-primary btn-cm-sm" onclick="PhotographerPortal.updateBooking('${CM.escapeHtml(b.booking_id)}','Completed')">Mark Completed</button>` : ""}
                    <button class="btn-cm btn-cm-outline btn-cm-sm" onclick="PhotographerPortal.viewBooking('${CM.escapeHtml(b.booking_id)}')">Details</button>
                  </div>
                </td>
              </tr>
            `
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `;
  }

  function renderRequests() {
    document.getElementById("phRequestsTable").innerHTML = renderBookingsTable(state.bookings);
  }

  async function updateBooking(id, status) {
    try {
      await CM.api(`/api/bookings/${encodeURIComponent(id)}/status`, {
        method: "PATCH",
        body: { status },
      });
      CM.toast(`Booking marked as ${status}.`, "success");
      await reloadAll();
    } catch (err) {
      CM.toast(err.message, "error");
    }
  }

  function viewBooking(id) {
    const b = state.bookings.find((item) => item.booking_id === id);
    if (!b) return;
    CM.openModal(
      `Booking ${b.booking_id}`,
      `<div class="d-grid gap-2 small">
        <div class="d-flex justify-content-between"><span class="text-secondary">Customer</span><strong>${CM.escapeHtml(b.customer_name)}</strong></div>
        <div class="d-flex justify-content-between"><span class="text-secondary">Email</span><strong>${CM.escapeHtml(b.customer_email)}</strong></div>
        <div class="d-flex justify-content-between"><span class="text-secondary">Mobile</span><strong>${CM.escapeHtml(b.customer_mobile)}</strong></div>
        <div class="d-flex justify-content-between"><span class="text-secondary">Category</span><strong>${CM.escapeHtml(b.category)}</strong></div>
        <div class="d-flex justify-content-between"><span class="text-secondary">Date &amp; Time</span><strong>${CM.escapeHtml(b.event_date)} at ${CM.escapeHtml(b.event_time)}</strong></div>
        <div class="d-flex justify-content-between"><span class="text-secondary">Venue</span><strong>${CM.escapeHtml(b.location)}</strong></div>
        <div class="d-flex justify-content-between"><span class="text-secondary">Price</span><strong>${CM.formatINR(b.price)}</strong></div>
        ${b.requirements ? `<div class="p-2 rounded bg-light mt-2"><strong>Requirements:</strong><br>${CM.escapeHtml(b.requirements)}</div>` : ""}
      </div>`
    );
  }

  function renderAvailability() {
    const el = document.getElementById("phAvailList");
    if (!state.availability.length) {
      el.innerHTML = `<div class="cm-empty">No calendar entries yet. Add open or blocked dates on the left.</div>`;
      return;
    }
    el.innerHTML = `<div class="d-grid gap-2">
      ${state.availability
        .map(
          (a) => `
        <div class="border rounded-3 p-2 px-3 d-flex justify-content-between align-items-center">
          <div>
            <strong>${CM.escapeHtml(a.date)}</strong>
            <span class="status-badge status-${CM.escapeHtml(a.status)} ms-2">${CM.escapeHtml(a.status)}</span>
            ${a.note ? `<div class="small text-secondary">${CM.escapeHtml(a.note)}</div>` : ""}
          </div>
          <button class="btn-cm btn-cm-danger btn-cm-sm" onclick="PhotographerPortal.removeAvail('${CM.escapeHtml(a.date)}')">Remove</button>
        </div>
      `
        )
        .join("")}
    </div>`;
  }

  async function removeAvail(dateStr) {
    await CM.api(`/api/availability/me/${encodeURIComponent(dateStr)}`, { method: "DELETE" });
    CM.toast(`Removed ${dateStr}`, "success");
    await reloadAll();
  }

  function renderServices() {
    const el = document.getElementById("phServicesList");
    if (!state.services.length) {
      el.innerHTML = `<div class="cm-empty">No packages created yet.</div>`;
      return;
    }
    el.innerHTML = state.services
      .map(
        (s) => `
      <div class="border rounded-4 p-3 d-flex justify-content-between align-items-center gap-3">
        <div>
          <span class="cm-chip cm-chip-accent mb-1">${CM.escapeHtml(s.category)}</span>
          <h6 class="fw-bold mb-1">${CM.escapeHtml(s.title)}</h6>
          <div class="small text-secondary">${CM.formatINR(s.price)} &bull; ${s.duration_hours} hrs &bull; ${CM.escapeHtml(s.deliverables)}</div>
        </div>
        <div class="d-flex gap-2">
          <button class="btn-cm btn-cm-outline btn-cm-sm" onclick="PhotographerPortal.editServiceModal('${CM.escapeHtml(s.service_id)}')">Edit</button>
          <button class="btn-cm btn-cm-danger btn-cm-sm" onclick="PhotographerPortal.deleteService('${CM.escapeHtml(s.service_id)}')">Delete</button>
        </div>
      </div>
    `
      )
      .join("");
  }

  function editServiceModal(sid) {
    const s = state.services.find((item) => item.service_id === sid);
    if (!s) return;
    CM.openModal(
      "Edit Service Package",
      `
        <form id="editServiceModalForm" class="d-grid gap-3">
          <div><label class="cm-label">Title</label><input class="cm-input" id="esTitle" value="${CM.escapeHtml(s.title)}" required></div>
          <div class="row g-2">
            <div class="col-6"><label class="cm-label">Price (₹)</label><input class="cm-input" id="esPrice" type="number" min="500" value="${Number(s.price)}" required></div>
            <div class="col-6"><label class="cm-label">Duration (hrs)</label><input class="cm-input" id="esHours" type="number" min="1" value="${Number(s.duration_hours)}" required></div>
          </div>
          <div><label class="cm-label">Deliverables</label><input class="cm-input" id="esDeliverables" value="${CM.escapeHtml(s.deliverables || "")}"></div>
          <div><label class="cm-label">Description</label><textarea class="cm-textarea" id="esDesc" rows="2">${CM.escapeHtml(s.description || "")}</textarea></div>
          <button type="submit" class="btn-cm btn-cm-primary">Save Changes</button>
        </form>
      `
    );
    document.getElementById("editServiceModalForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await CM.api(`/api/photographers/me/services/${encodeURIComponent(sid)}`, {
          method: "PUT",
          body: {
            title: document.getElementById("esTitle").value.trim(),
            price: Number(document.getElementById("esPrice").value),
            duration_hours: Number(document.getElementById("esHours").value),
            deliverables: document.getElementById("esDeliverables").value.trim(),
            description: document.getElementById("esDesc").value.trim(),
          },
        });
        CM.closeModal();
        CM.toast("Service updated.", "success");
        await reloadAll();
      } catch (err) {
        CM.toast(err.message, "error");
      }
    });
  }

  async function deleteService(sid) {
    await CM.api(`/api/photographers/me/services/${encodeURIComponent(sid)}`, { method: "DELETE" });
    CM.toast("Service deleted.", "success");
    await reloadAll();
  }

  function renderPortfolio() {
    const grid = document.getElementById("phPortfolioGrid");
    const items = state.profile.portfolio || [];
    if (!items.length) {
      grid.innerHTML = `<div class="col-12"><div class="cm-empty">Upload your first portfolio image above.</div></div>`;
      return;
    }
    grid.innerHTML = items
      .map(
        (i) => `
      <div class="col-md-4">
        <div class="cm-card">
          <img src="${CM.escapeHtml(i.url)}" alt="${CM.escapeHtml(i.title)}" style="height:200px;width:100%;object-fit:cover;" onerror="this.src='/static/images/sample-wedding.svg'">
          <div class="p-3 d-flex justify-content-between align-items-center">
            <div>
              <div class="fw-semibold small">${CM.escapeHtml(i.title)}</div>
              <span class="cm-chip">${CM.escapeHtml(i.category)}</span>
            </div>
            <button class="btn-cm btn-cm-danger btn-cm-sm" onclick="PhotographerPortal.deletePortfolio('${CM.escapeHtml(i.id)}')">Remove</button>
          </div>
        </div>
      </div>
    `
      )
      .join("");
  }

  async function deletePortfolio(id) {
    await CM.api(`/api/photographers/me/portfolio/${encodeURIComponent(id)}`, { method: "DELETE" });
    CM.toast("Portfolio item removed.", "success");
    await reloadAll();
  }

  function renderEarnings() {
    const s = state.stats;
    document.getElementById("phEarningsKpis").innerHTML = `
      <div class="cm-stat-box"><div class="cm-stat-value">${CM.formatINR(s.completed_revenue || 0)}</div><div class="cm-stat-label">Completed Revenue</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${CM.formatINR(s.projected_revenue || 0)}</div><div class="cm-stat-label">Confirmed + Pipeline</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${s.completed_bookings || 0}</div><div class="cm-stat-label">Completed Shoots</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${s.total_bookings || 0}</div><div class="cm-stat-label">Total Inquiries</div></div>
    `;
    const rList = document.getElementById("phReviewsList");
    rList.innerHTML = state.reviews.length
      ? state.reviews
          .map(
            (r) => `
          <div class="border-bottom py-3">
            <div class="d-flex justify-content-between"><strong>${CM.escapeHtml(r.customer_name)}</strong><span class="text-warning">${"★".repeat(r.rating)}</span></div>
            <p class="small text-secondary mb-0">${CM.escapeHtml(r.comment)}</p>
          </div>`
          )
          .join("")
      : `<div class="cm-empty">No client reviews yet.</div>`;
  }

  function renderNotifications() {
    const el = document.getElementById("phNotificationsList");
    if (!state.notifications.length) {
      el.innerHTML = `<div class="cm-empty">No notifications yet.</div>`;
      return;
    }
    el.innerHTML = state.notifications
      .map(
        (n) => `
      <div class="cm-card p-3 d-flex justify-content-between align-items-center ${n.read ? "opacity-75" : "border-warning"}">
        <div>
          <div class="fw-bold">${CM.escapeHtml(n.title)}</div>
          <div class="small text-secondary">${CM.escapeHtml(n.message)}</div>
        </div>
        ${!n.read ? `<button class="btn-cm btn-cm-outline btn-cm-sm" onclick="PhotographerPortal.markRead('${CM.escapeHtml(n.notification_id)}')">Mark Read</button>` : ""}
      </div>
    `
      )
      .join("");
  }

  async function markRead(id) {
    await CM.api(`/api/notifications/${encodeURIComponent(id)}/read`, { method: "PATCH" });
    await reloadAll();
  }

  function hydrateProfileForm() {
    const p = state.profile;
    document.getElementById("pProfName").value = p.full_name || "";
    document.getElementById("pProfCity").value = p.city || "";
    document.getElementById("pProfPhone").value = p.phone || "";
    document.getElementById("pProfExp").value = p.experience_years || 0;
    document.getElementById("pProfPrice").value = p.starting_price || 0;
    document.getElementById("pProfDesc").value = p.description || "";
    document.getElementById("pProfAvatarPreview").src = p.profile_image || "/static/images/avatar-default.svg";
  }

  function setupForms() {
    document.getElementById("phAvailForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await CM.api("/api/availability/me", {
          method: "POST",
          body: {
            date: document.getElementById("phAvailDate").value,
            status: document.getElementById("phAvailStatus").value,
            note: document.getElementById("phAvailNote").value.trim(),
          },
        });
        CM.toast("Availability updated!", "success");
        e.target.reset();
        await reloadAll();
      } catch (err) {
        CM.toast(err.message, "error");
      }
    });

    document.getElementById("phServiceForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await CM.api("/api/photographers/me/services", {
          method: "POST",
          body: {
            title: document.getElementById("srvTitle").value.trim(),
            category: document.getElementById("srvCategory").value,
            price: Number(document.getElementById("srvPrice").value),
            duration_hours: Number(document.getElementById("srvHours").value),
            deliverables: document.getElementById("srvDeliverables").value.trim(),
            description: document.getElementById("srvDesc").value.trim(),
          },
        });
        CM.toast("Service package created!", "success");
        e.target.reset();
        await reloadAll();
      } catch (err) {
        CM.toast(err.message, "error");
      }
    });

    document.getElementById("phPortfolioForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData();
      fd.append("title", document.getElementById("pfTitle").value.trim());
      fd.append("category", document.getElementById("pfCat").value);
      fd.append("image", document.getElementById("pfFile").files[0]);
      try {
        await CM.api("/api/photographers/me/portfolio", { method: "POST", body: fd });
        CM.toast("Portfolio image uploaded!", "success");
        e.target.reset();
        await reloadAll();
      } catch (err) {
        CM.toast(err.message, "error");
      }
    });

    document.getElementById("phProfileForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await CM.api("/api/photographers/me", {
          method: "PUT",
          body: {
            full_name: document.getElementById("pProfName").value.trim(),
            city: document.getElementById("pProfCity").value.trim(),
            phone: document.getElementById("pProfPhone").value.trim(),
            experience_years: Number(document.getElementById("pProfExp").value),
            starting_price: Number(document.getElementById("pProfPrice").value),
            description: document.getElementById("pProfDesc").value.trim(),
          },
        });
        CM.toast("Studio profile saved!", "success");
        await reloadAll();
      } catch (err) {
        CM.toast(err.message, "error");
      }
    });

    document.getElementById("phAvatarForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData();
      fd.append("image", document.getElementById("pProfAvatarFile").files[0]);
      try {
        await CM.api("/api/photographers/me/profile-image", { method: "POST", body: fd });
        CM.toast("Profile photo updated!", "success");
        await reloadAll();
      } catch (err) {
        CM.toast(err.message, "error");
      }
    });

    document.getElementById("phAiBioBtn")?.addEventListener("click", async () => {
      try {
        const res = await CM.api("/api/ai/generate-bio", {
          method: "POST",
          body: {
            full_name: document.getElementById("pProfName").value.trim(),
            city: document.getElementById("pProfCity").value.trim(),
            categories: state.profile.categories,
            experience_years: Number(document.getElementById("pProfExp").value),
            styles: state.profile.styles,
          },
        });
        document.getElementById("pProfDesc").value = res.bio;
        CM.toast("AI bio generated! Click Save to publish.", "success");
      } catch (err) {
        CM.toast(err.message, "error");
      }
    });

    document.getElementById("phMarkAllReadBtn")?.addEventListener("click", async () => {
      await CM.api("/api/notifications/read-all", { method: "POST" });
      await reloadAll();
    });
  }

  document.addEventListener("DOMContentLoaded", init);
  return { switchTab, updateBooking, viewBooking, removeAvail, editServiceModal, deleteService, deletePortfolio, markRead };
})();
