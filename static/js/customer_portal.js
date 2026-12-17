/**
 * Customer Portal Controller (Overview, Booking, Search, AI, Reviews, Notifications, Profile)
 */
const CustomerPortal = (() => {
  let state = {
    user: null,
    photographers: [],
    bookings: [],
    notifications: [],
    selectedServices: [],
  };

  function switchTab(tabName) {
    document.querySelectorAll(".cust-tab").forEach((el) => el.classList.add("d-none"));
    document.getElementById(`tab-${tabName}`)?.classList.remove("d-none");
    document.querySelectorAll(".cm-sidebar-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.tab === tabName);
    });
  }

  async function init() {
    const root = document.getElementById("customerPortalRoot");
    if (!root) return;

    const user = await CM.syncSession();
    if (!user || user.role !== "customer") {
      document.getElementById("custAuthGuard").classList.remove("d-none");
      return;
    }

    state.user = user;
    document.getElementById("custPortalContent").classList.remove("d-none");
    document.getElementById("custSidebarName").textContent = user.full_name;

    document.querySelectorAll(".cm-sidebar-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    await Promise.all([loadPhotographers(), loadBookings(), loadNotifications()]);
    hydrateProfileForm();
    setupBookingForm(root.dataset.prefillPhotographer, root.dataset.prefillService);
    setupSearch();
    setupAiTab();
    setupProfileForm();

    const initialTab = root.dataset.initialTab || "overview";
    switchTab(initialTab);

    if (root.dataset.bookingId) {
      openBookingModal(root.dataset.bookingId);
    }
  }

  async function loadPhotographers() {
    const res = await CM.api("/api/photographers");
    state.photographers = res.photographers || [];
    const select = document.getElementById("bkPhotographer");
    if (select) {
      select.innerHTML =
        `<option value="">Select Photographer...</option>` +
        state.photographers
          .map(
            (p) =>
              `<option value="${CM.escapeHtml(p.photographer_id)}">${CM.escapeHtml(p.full_name)} (${CM.escapeHtml(p.city)} - ${CM.formatINR(p.starting_price)})</option>`
          )
          .join("");
    }
  }

  async function loadBookings() {
    const filter = document.getElementById("custBookingStatusFilter")?.value || "all";
    const res = await CM.api(`/api/bookings?status=${encodeURIComponent(filter)}`);
    state.bookings = res.bookings || [];
    renderOverview();
    renderBookingsList();
    renderReviewsPanel();
  }

  async function loadNotifications() {
    const res = await CM.api("/api/notifications");
    state.notifications = res.notifications || [];
    const badge = document.getElementById("custNotifBadge");
    if (badge) {
      badge.textContent = res.unread_count || 0;
      badge.classList.toggle("d-none", !res.unread_count);
    }
    renderNotifications();
  }

  function renderOverview() {
    const bks = state.bookings;
    const total = bks.length;
    const confirmed = bks.filter((b) => b.status === "Confirmed").length;
    const pending = bks.filter((b) => b.status === "Pending" || b.status === "Accepted").length;
    const completed = bks.filter((b) => b.status === "Completed").length;

    document.getElementById("custKpis").innerHTML = `
      <div class="cm-stat-box"><div class="cm-stat-value">${total}</div><div class="cm-stat-label">Total Bookings</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${pending}</div><div class="cm-stat-label">Awaiting Confirmation</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${confirmed}</div><div class="cm-stat-label">Confirmed Shoots</div></div>
      <div class="cm-stat-box"><div class="cm-stat-value">${completed}</div><div class="cm-stat-label">Completed Sessions</div></div>
    `;

    const recentEl = document.getElementById("custRecentBookings");
    if (!bks.length) {
      recentEl.innerHTML = `<div class="cm-empty">No bookings yet. Use AI Finder or Book a Photographer to reserve your first shoot!</div>`;
      return;
    }
    recentEl.innerHTML = renderBookingTable(bks.slice(0, 5));
  }

  function renderBookingTable(items) {
    return `
      <div class="cm-table-wrap">
        <table class="cm-table">
          <thead>
            <tr>
              <th>Photographer</th>
              <th>Category &amp; Package</th>
              <th>Date &amp; Time</th>
              <th>Price</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            ${items
              .map(
                (b) => `
              <tr>
                <td>
                  <strong>${CM.escapeHtml(b.photographer_name)}</strong>
                  <div class="small text-secondary">${CM.escapeHtml(b.location)}</div>
                </td>
                <td>
                  <div>${CM.escapeHtml(b.category)}</div>
                  <small class="text-secondary">${CM.escapeHtml(b.service_title || "")}</small>
                </td>
                <td>${CM.escapeHtml(b.event_date)}<br><small class="text-secondary">${CM.escapeHtml(b.event_time)}</small></td>
                <td><strong>${CM.formatINR(b.price)}</strong></td>
                <td><span class="status-badge status-${CM.escapeHtml(b.status)}">${CM.escapeHtml(b.status)}</span></td>
                <td>
                  <div class="d-flex flex-wrap gap-1">
                    <button class="btn-cm btn-cm-outline btn-cm-sm" onclick="CustomerPortal.openBookingModal('${CM.escapeHtml(b.booking_id)}')">Details</button>
                    ${
                      b.status === "Accepted"
                        ? `<button class="btn-cm btn-cm-primary btn-cm-sm" onclick="CustomerPortal.changeStatus('${CM.escapeHtml(b.booking_id)}','Confirmed')">Confirm</button>`
                        : ""
                    }
                    ${
                      ["Pending", "Accepted", "Confirmed"].includes(b.status)
                        ? `<button class="btn-cm btn-cm-danger btn-cm-sm" onclick="CustomerPortal.changeStatus('${CM.escapeHtml(b.booking_id)}','Cancelled')">Cancel</button>`
                        : ""
                    }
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

  function renderBookingsList() {
    const el = document.getElementById("custBookingsList");
    if (!state.bookings.length) {
      el.innerHTML = `<div class="cm-empty">No bookings match this filter.</div>`;
      return;
    }
    el.innerHTML = renderBookingTable(state.bookings);
  }

  async function openBookingModal(bookingId) {
    try {
      const res = await CM.api(`/api/bookings/${encodeURIComponent(bookingId)}`);
      const b = res.booking;
      CM.openModal(
        `Booking ${b.booking_id}`,
        `
          <div class="d-grid gap-2 small">
            <div class="d-flex justify-content-between"><span class="text-secondary">Status</span><span class="status-badge status-${CM.escapeHtml(b.status)}">${CM.escapeHtml(b.status)}</span></div>
            <div class="d-flex justify-content-between"><span class="text-secondary">Photographer</span><strong>${CM.escapeHtml(b.photographer_name)}</strong></div>
            <div class="d-flex justify-content-between"><span class="text-secondary">Category</span><strong>${CM.escapeHtml(b.category)}</strong></div>
            <div class="d-flex justify-content-between"><span class="text-secondary">Package</span><strong>${CM.escapeHtml(b.service_title || "Standard")}</strong></div>
            <div class="d-flex justify-content-between"><span class="text-secondary">Date &amp; Time</span><strong>${CM.escapeHtml(b.event_date)} at ${CM.escapeHtml(b.event_time)}</strong></div>
            <div class="d-flex justify-content-between"><span class="text-secondary">Location</span><strong>${CM.escapeHtml(b.location)}</strong></div>
            <div class="d-flex justify-content-between"><span class="text-secondary">Price</span><strong>${CM.formatINR(b.price)}</strong></div>
            <div class="d-flex justify-content-between"><span class="text-secondary">Payment Status</span><strong>${CM.escapeHtml(b.payment_status || "Pending")}</strong></div>
            ${b.requirements ? `<div class="p-2 rounded bg-light mt-2"><strong>Requirements:</strong><br>${CM.escapeHtml(b.requirements)}</div>` : ""}
          </div>
        `
      );
    } catch (err) {
      CM.toast(err.message, "error");
    }
  }

  async function changeStatus(bookingId, status) {
    try {
      await CM.api(`/api/bookings/${encodeURIComponent(bookingId)}/status`, {
        method: "PATCH",
        body: { status },
      });
      CM.toast(`Booking updated to ${status}.`, "success");
      await Promise.all([loadBookings(), loadNotifications()]);
    } catch (err) {
      CM.toast(err.message, "error");
    }
  }

  function setupBookingForm(prefillPid, prefillSid) {
    const phSelect = document.getElementById("bkPhotographer");
    const srvSelect = document.getElementById("bkService");
    const catSelect = document.getElementById("bkCategory");
    const dateInput = document.getElementById("bkDate");
    const timeInput = document.getElementById("bkTime");
    const locInput = document.getElementById("bkLocation");
    const availBanner = document.getElementById("bkAvailBanner");

    const params = new URLSearchParams(window.location.search);
    const pid = prefillPid || params.get("photographer_id") || "";
    const sid = prefillSid || params.get("service_id") || "";
    if (params.get("date") && dateInput) dateInput.value = params.get("date");
    if (params.get("category") && catSelect) catSelect.value = params.get("category");

    async function loadServicesForPhotographer(selectedId, targetSid = "") {
      state.selectedServices = [];
      srvSelect.innerHTML = `<option value="">Standard Custom Session</option>`;
      if (!selectedId) return updateSummary();
      try {
        const res = await CM.api(`/api/photographers/${encodeURIComponent(selectedId)}`);
        state.selectedServices = res.services || [];
        state.selectedServices.forEach((s) => {
          const opt = document.createElement("option");
          opt.value = s.service_id;
          opt.textContent = `${s.title} (${CM.formatINR(s.price)} • ${s.duration_hours} hrs)`;
          srvSelect.appendChild(opt);
        });
        if (targetSid) srvSelect.value = targetSid;
      } catch {
        // Ignore
      }
      updateSummary();
    }

    function updateSummary() {
      const pidVal = phSelect.value;
      const ph = state.photographers.find((p) => p.photographer_id === pidVal);
      const srv = state.selectedServices.find((s) => s.service_id === srvSelect.value);
      const price = srv ? srv.price : ph ? ph.starting_price : 0;
      const duration = srv ? srv.duration_hours : 4;

      document.getElementById("bkSummaryBox").innerHTML = ph
        ? `
          <div class="d-flex justify-content-between"><span class="text-secondary">Photographer</span><strong>${CM.escapeHtml(ph.full_name)}</strong></div>
          <div class="d-flex justify-content-between"><span class="text-secondary">Category</span><strong>${CM.escapeHtml(catSelect.value)}</strong></div>
          <div class="d-flex justify-content-between"><span class="text-secondary">Package</span><strong>${CM.escapeHtml(srv ? srv.title : "Standard Session")}</strong></div>
          <div class="d-flex justify-content-between"><span class="text-secondary">Duration</span><strong>${duration} hours</strong></div>
          <div class="d-flex justify-content-between"><span class="text-secondary">Date &amp; Time</span><strong>${CM.escapeHtml(dateInput.value || "TBD")} ${CM.escapeHtml(timeInput.value)}</strong></div>
          <div class="d-flex justify-content-between border-top pt-2 mt-2 fs-6"><span>Estimated Total</span><strong>${CM.formatINR(price)}</strong></div>
        `
        : `<div class="text-secondary">Select a photographer to preview booking summary.</div>`;
    }

    phSelect?.addEventListener("change", () => loadServicesForPhotographer(phSelect.value));
    [srvSelect, catSelect, dateInput, timeInput, locInput].forEach((el) =>
      el?.addEventListener("change", updateSummary)
    );

    if (pid && phSelect) {
      phSelect.value = pid;
      loadServicesForPhotographer(pid, sid);
    } else {
      updateSummary();
    }

    document.getElementById("bkCheckAvailBtn")?.addEventListener("click", async () => {
      if (!phSelect.value || !dateInput.value) {
        availBanner.innerHTML = `<span class="text-danger">Select a photographer and event date first.</span>`;
        return;
      }
      try {
        const res = await CM.api(
          `/api/availability/${encodeURIComponent(phSelect.value)}/check?date=${encodeURIComponent(
            dateInput.value
          )}&time=${encodeURIComponent(timeInput.value || "10:00")}`
        );
        availBanner.innerHTML = res.available
          ? `<span class="text-success fw-semibold">&#10003; ${CM.escapeHtml(res.reason)}</span>`
          : `<span class="text-danger fw-semibold">&#10007; ${CM.escapeHtml(res.reason)}</span>`;
      } catch (err) {
        availBanner.innerHTML = `<span class="text-danger">${CM.escapeHtml(err.message)}</span>`;
      }
    });

    document.getElementById("bookingForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await CM.api("/api/bookings", {
          method: "POST",
          body: {
            photographer_id: phSelect.value,
            category: catSelect.value,
            service_id: srvSelect.value,
            event_date: dateInput.value,
            event_time: timeInput.value,
            location: locInput.value.trim(),
            requirements: document.getElementById("bkReq").value.trim(),
          },
        });
        CM.toast(res.message, "success");
        e.target.reset();
        await Promise.all([loadBookings(), loadNotifications()]);
        switchTab("bookings");
      } catch (err) {
        CM.toast(err.message, "error");
        availBanner.innerHTML = `<span class="text-danger fw-semibold">${CM.escapeHtml(err.message)}</span>`;
      }
    });

    document.getElementById("custBookingStatusFilter")?.addEventListener("change", loadBookings);
  }

  function setupSearch() {
    const grid = document.getElementById("custSearchGrid");
    async function run() {
      const q = document.getElementById("custSearchQ").value.trim();
      const cat = document.getElementById("custSearchCat").value;
      const res = await CM.api(`/api/photographers?q=${encodeURIComponent(q)}&category=${encodeURIComponent(cat)}`);
      const items = res.photographers || [];
      grid.innerHTML = items.length
        ? items.map((p) => `<div class="col-md-6 col-xl-4">${CM.renderPhotographerCard(p)}</div>`).join("")
        : `<div class="col-12"><div class="cm-empty">No photographers matched your query.</div></div>`;
    }
    document.getElementById("custSearchBtn")?.addEventListener("click", run);
    run();
  }

  function setupAiTab() {
    document.getElementById("custAiForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const box = document.getElementById("custAiResults");
      box.innerHTML = `<div class="py-4"><div class="cm-spinner"></div></div>`;
      try {
        const res = await CM.api("/api/ai/recommend", {
          method: "POST",
          body: {
            category: document.getElementById("cAiCat").value,
            city: document.getElementById("cAiCity").value.trim(),
            event_date: document.getElementById("cAiDate").value,
            budget: document.getElementById("cAiBudget").value || null,
            style: document.getElementById("cAiStyle").value,
            indoor_outdoor: document.getElementById("cAiSetting").value,
          },
        });
        const recs = res.recommendations || [];
        box.innerHTML = recs
          .map(
            (r) => `
          <div class="cm-card p-3 d-flex flex-wrap justify-content-between align-items-center gap-3">
            <div>
              <span class="ai-match-pill mb-1">${r.match_percentage}% Match</span>
              <h5 class="fw-bold mb-1">${CM.escapeHtml(r.photographer.full_name)} (${CM.escapeHtml(r.photographer.city)})</h5>
              <p class="small text-secondary mb-1">${CM.escapeHtml(r.why_recommended)}</p>
              <small class="fw-semibold">${CM.formatINR(r.starting_price)} &bull; ${CM.escapeHtml(r.availability.label)}</small>
            </div>
            <button class="btn-cm btn-cm-primary btn-cm-sm" onclick="CustomerPortal.prefillBook('${CM.escapeHtml(r.photographer.photographer_id)}')">Book Now</button>
          </div>
        `
          )
          .join("");
      } catch (err) {
        box.innerHTML = `<div class="cm-empty">${CM.escapeHtml(err.message)}</div>`;
      }
    });
  }

  function prefillBook(photographerId) {
    const sel = document.getElementById("bkPhotographer");
    if (sel) {
      sel.value = photographerId;
      sel.dispatchEvent(new Event("change"));
    }
    switchTab("book");
  }

  function renderReviewsPanel() {
    const panel = document.getElementById("custReviewsPanel");
    const completed = state.bookings.filter((b) => b.status === "Completed");
    if (!completed.length) {
      panel.innerHTML = `<div class="cm-empty">Complete a shoot first to rate and review your photographer.</div>`;
      return;
    }
    panel.innerHTML = `<div class="d-grid gap-3">
      ${completed
        .map((b) =>
          b.has_review && b.review
            ? `
          <div class="cm-card p-4">
            <div class="d-flex justify-content-between">
              <strong>${CM.escapeHtml(b.photographer_name)} — ${CM.escapeHtml(b.category)}</strong>
              <span class="text-warning fw-bold">${"★".repeat(b.review.rating)}</span>
            </div>
            <p class="text-secondary mt-2 mb-0">"${CM.escapeHtml(b.review.comment)}"</p>
          </div>
        `
            : `
          <div class="cm-card p-4">
            <h5 class="fw-bold mb-2">Review ${CM.escapeHtml(b.photographer_name)} (${CM.escapeHtml(b.event_date)})</h5>
            <form class="row g-2" onsubmit="CustomerPortal.submitReview(event, '${CM.escapeHtml(b.booking_id)}')">
              <div class="col-md-3">
                <select class="cm-select" id="revRate_${CM.escapeHtml(b.booking_id)}">
                  <option value="5">5 Stars</option>
                  <option value="4">4 Stars</option>
                  <option value="3">3 Stars</option>
                  <option value="2">2 Stars</option>
                  <option value="1">1 Star</option>
                </select>
              </div>
              <div class="col-md-7">
                <input class="cm-input" id="revText_${CM.escapeHtml(b.booking_id)}" required placeholder="Share your experience...">
              </div>
              <div class="col-md-2 d-grid">
                <button type="submit" class="btn-cm btn-cm-primary btn-cm-sm">Submit</button>
              </div>
            </form>
          </div>
        `
        )
        .join("")}
    </div>`;
  }

  async function submitReview(event, bookingId) {
    event.preventDefault();
    const rating = document.getElementById(`revRate_${bookingId}`).value;
    const comment = document.getElementById(`revText_${bookingId}`).value.trim();
    try {
      await CM.api("/api/reviews", {
        method: "POST",
        body: { booking_id: bookingId, rating: Number(rating), comment },
      });
      CM.toast("Thank you! Review published.", "success");
      await loadBookings();
    } catch (err) {
      CM.toast(err.message, "error");
    }
  }

  function renderNotifications() {
    const list = document.getElementById("custNotificationsList");
    if (!state.notifications.length) {
      list.innerHTML = `<div class="cm-empty">No notifications yet.</div>`;
      return;
    }
    list.innerHTML = state.notifications
      .map(
        (n) => `
      <div class="cm-card p-3 d-flex justify-content-between align-items-center ${n.read ? "opacity-75" : "border-warning"}">
        <div>
          <div class="fw-bold">${CM.escapeHtml(n.title)} ${!n.read ? '<span class="cm-chip cm-chip-accent ms-1">New</span>' : ""}</div>
          <div class="small text-secondary">${CM.escapeHtml(n.message)}</div>
          <small class="text-secondary">${CM.escapeHtml((n.created_at || "").slice(0, 16).replace("T", " "))}</small>
        </div>
        ${!n.read ? `<button class="btn-cm btn-cm-outline btn-cm-sm" onclick="CustomerPortal.markRead('${CM.escapeHtml(n.notification_id)}')">Mark Read</button>` : ""}
      </div>
    `
      )
      .join("");
  }

  async function markRead(id) {
    await CM.api(`/api/notifications/${encodeURIComponent(id)}/read`, { method: "PATCH" });
    await loadNotifications();
  }

  document.getElementById("custMarkAllReadBtn")?.addEventListener("click", async () => {
    await CM.api("/api/notifications/read-all", { method: "POST" });
    await loadNotifications();
  });

  function hydrateProfileForm() {
    const u = state.user;
    document.getElementById("profName").value = u.full_name || "";
    document.getElementById("profEmail").value = u.email || "";
    document.getElementById("profMobile").value = u.mobile || "";
    document.getElementById("profCity").value = u.city || "";
    if (u.preferred_category) document.getElementById("profCategory").value = u.preferred_category;
  }

  function setupProfileForm() {
    document.getElementById("custProfileForm")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await CM.api("/api/auth/me", {
          method: "PUT",
          body: {
            full_name: document.getElementById("profName").value.trim(),
            mobile: document.getElementById("profMobile").value.trim(),
            city: document.getElementById("profCity").value.trim(),
            preferred_category: document.getElementById("profCategory").value,
          },
        });
        CM.setSession(CM.getToken(), res.user);
        CM.toast("Profile updated!", "success");
      } catch (err) {
        CM.toast(err.message, "error");
      }
    });
  }

  document.addEventListener("DOMContentLoaded", init);
  return { switchTab, openBookingModal, changeStatus, prefillBook, submitReview, markRead };
})();
