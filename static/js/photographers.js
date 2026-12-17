/**
 * Public & Customer Photographer Search, Filtering, Sorting & AI Smart Search
 */
document.addEventListener("DOMContentLoaded", () => {
  const params = new URLSearchParams(window.location.search);
  const qEl = document.getElementById("filterQ");
  const locEl = document.getElementById("filterLocation");
  const catEl = document.getElementById("filterCategory");
  const minPEl = document.getElementById("filterMinPrice");
  const maxPEl = document.getElementById("filterMaxPrice");
  const rateEl = document.getElementById("filterRating");
  const expEl = document.getElementById("filterExp");
  const dateEl = document.getElementById("filterDate");
  const sortEl = document.getElementById("filterSort");
  const grid = document.getElementById("photographersGrid");
  const countLabel = document.getElementById("resultsCountLabel");
  const smartBanner = document.getElementById("smartSearchBanner");

  if (params.get("category") && catEl) catEl.value = params.get("category");
  if (params.get("city") && locEl) locEl.value = params.get("city");
  if (params.get("q") && qEl) qEl.value = params.get("q");

  async function loadPhotographers() {
    if (!grid) return;
    grid.innerHTML = `<div class="col-12 py-5"><div class="cm-spinner"></div></div>`;
    if (smartBanner) smartBanner.textContent = "";

    const qs = new URLSearchParams();
    if (qEl && qEl.value.trim()) qs.set("q", qEl.value.trim());
    if (locEl && locEl.value.trim()) qs.set("location", locEl.value.trim());
    if (catEl && catEl.value) qs.set("category", catEl.value);
    if (minPEl && minPEl.value) qs.set("min_price", minPEl.value);
    if (maxPEl && maxPEl.value) qs.set("max_price", maxPEl.value);
    if (rateEl && rateEl.value) qs.set("min_rating", rateEl.value);
    if (expEl && expEl.value) qs.set("min_experience", expEl.value);
    if (dateEl && dateEl.value) qs.set("date", dateEl.value);
    if (sortEl && sortEl.value) qs.set("sort", sortEl.value);

    try {
      const data = await CM.api(`/api/photographers?${qs.toString()}`);
      renderResults(data.photographers || []);
    } catch (err) {
      grid.innerHTML = `<div class="col-12"><div class="cm-empty">${CM.escapeHtml(err.message)}</div></div>`;
    }
  }

  async function runSmartSearch(queryText) {
    if (!queryText) return loadPhotographers();
    grid.innerHTML = `<div class="col-12 py-5"><div class="cm-spinner"></div></div>`;
    try {
      const data = await CM.api(`/api/ai/smart-search?q=${encodeURIComponent(queryText)}`);
      const intent = data.parsed_intent || {};
      const parts = [];
      if (intent.category) parts.push(`Category: ${intent.category}`);
      if (intent.city) parts.push(`City: ${intent.city}`);
      if (intent.max_budget) parts.push(`Max Budget: ${CM.formatINR(intent.max_budget)}`);
      if (intent.style) parts.push(`Style: ${intent.style}`);
      if (intent.indoor_outdoor) parts.push(`Setting: ${intent.indoor_outdoor}`);
      if (smartBanner) {
        smartBanner.innerHTML = `<strong>AI Detected Intent:</strong> ${
          parts.length ? CM.escapeHtml(parts.join(" • ")) : "Keyword semantic match"
        }`;
      }
      renderResults(data.photographers || []);
    } catch (err) {
      CM.toast(err.message, "error");
    }
  }

  function renderResults(items) {
    if (countLabel) {
      countLabel.textContent = `${items.length} verified photographer${items.length === 1 ? "" : "s"} found`;
    }
    if (!items.length) {
      grid.innerHTML = `
        <div class="col-12">
          <div class="cm-empty">
            <h5 class="fw-bold">No matching photographers found</h5>
            <p class="mb-3">Try widening your budget, clearing the date filter, or using our AI Photographer Finder.</p>
            <a href="/ai-finder" class="btn-cm btn-cm-primary btn-cm-sm">Try AI Photographer Finder</a>
          </div>
        </div>`;
      return;
    }
    grid.innerHTML = items
      .map((ph) => {
        const badge = ph.availability_on_date
          ? `<span class="status-badge status-available">${CM.escapeHtml(ph.availability_on_date.label)}</span>`
          : "";
        return `<div class="col-md-6 col-lg-4">${CM.renderPhotographerCard(ph, badge)}</div>`;
      })
      .join("");
  }

  document.getElementById("runFilterBtn")?.addEventListener("click", loadPhotographers);
  document.getElementById("aiSmartSearchBtn")?.addEventListener("click", () => {
    runSmartSearch(qEl?.value.trim() || "");
  });
  document.getElementById("resetFiltersBtn")?.addEventListener("click", () => {
    [qEl, locEl, catEl, minPEl, maxPEl, rateEl, expEl, dateEl].forEach((el) => {
      if (el) el.value = "";
    });
    if (sortEl) sortEl.value = "recommended";
    loadPhotographers();
  });
  sortEl?.addEventListener("change", loadPhotographers);

  if (params.get("smart")) {
    if (qEl) qEl.value = params.get("smart");
    runSmartSearch(params.get("smart"));
  } else {
    loadPhotographers();
  }
});
