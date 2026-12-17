/**
 * AI Photographer Finder 8-Question Recommendation Handler
 */
document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("aiFinderForm");
  const container = document.getElementById("aiMatchesContainer");
  const sub = document.getElementById("aiResultsSub");

  const params = new URLSearchParams(window.location.search);
  if (params.get("category")) document.getElementById("aiCategory").value = params.get("category");
  if (params.get("city")) document.getElementById("aiCity").value = params.get("city");

  async function runRecommendation() {
    container.innerHTML = `<div class="py-5"><div class="cm-spinner"></div></div>`;
    const payload = {
      category: document.getElementById("aiCategory").value,
      city: document.getElementById("aiCity").value.trim(),
      event_date: document.getElementById("aiDate").value,
      budget: document.getElementById("aiBudget").value || null,
      style: document.getElementById("aiStyle").value,
      indoor_outdoor: document.getElementById("aiSetting").value,
      experience_preference: document.getElementById("aiExp").value,
      special_requirements: document.getElementById("aiNotes").value.trim(),
    };

    try {
      const data = await CM.api("/api/ai/recommend", { method: "POST", body: payload });
      const recs = data.recommendations || [];
      if (sub) {
        sub.textContent = `Showing ${recs.length} personalized matches (AI engine: ${data.ai_provider}).`;
      }
      if (!recs.length) {
        container.innerHTML = `<div class="cm-empty">No verified photographers available yet.</div>`;
        return;
      }

      container.innerHTML = recs
        .map((r) => {
          const ph = r.photographer;
          const avail = r.availability || {};
          const availClass =
            avail.is_available === true
              ? "status-available"
              : avail.is_available === false
              ? "status-blocked"
              : "status-Pending";

          return `
            <div class="cm-card p-4">
              <div class="d-flex flex-wrap justify-content-between align-items-start gap-3 mb-3">
                <div class="d-flex align-items-center gap-3">
                  <img src="${CM.escapeHtml(ph.profile_image)}" alt="${CM.escapeHtml(ph.full_name)}"
                       class="rounded-3" style="width:68px;height:68px;object-fit:cover;"
                       onerror="this.src='/static/images/avatar-default.svg'">
                  <div>
                    <h4 class="fw-bold mb-1">${CM.escapeHtml(ph.full_name)}</h4>
                    <div class="small text-secondary">
                      ${CM.escapeHtml(ph.city)} &bull; ${r.experience_years} yrs exp &bull; ★ ${Number(r.rating || 0).toFixed(1)} (${ph.review_count || 0})
                    </div>
                  </div>
                </div>
                <div class="text-end">
                  <span class="ai-match-pill">${r.match_percentage}% Match</span>
                  <div class="fw-bold mt-2">${CM.formatINR(r.starting_price)}</div>
                </div>
              </div>

              <div class="p-3 rounded-3 mb-3" style="background: var(--bg-muted);">
                <div class="small fw-bold text-uppercase text-secondary mb-1">Why Recommended</div>
                <div class="small">${CM.escapeHtml(r.why_recommended)}</div>
              </div>

              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
                <span class="status-badge ${availClass}">${CM.escapeHtml(avail.label || "Check Calendar")}</span>
                <div class="d-flex gap-2">
                  <a href="/photographers/${CM.escapeHtml(ph.photographer_id)}" class="btn-cm btn-cm-outline btn-cm-sm">View Profile</a>
                  <a href="/customer/book?photographer_id=${CM.escapeHtml(ph.photographer_id)}${
                    payload.event_date ? `&date=${encodeURIComponent(payload.event_date)}` : ""
                  }${payload.category ? `&category=${encodeURIComponent(payload.category)}` : ""}"
                     class="btn-cm btn-cm-primary btn-cm-sm">Book Now</a>
                </div>
              </div>
            </div>
          `;
        })
        .join("");
    } catch (err) {
      container.innerHTML = `<div class="cm-empty">${CM.escapeHtml(err.message)}</div>`;
      CM.toast(err.message, "error");
    }
  }

  form?.addEventListener("submit", (e) => {
    e.preventDefault();
    runRecommendation();
  });

  // Auto-run once if prefilled via URL params
  if (params.get("category") || params.get("city")) {
    runRecommendation();
  }
});
