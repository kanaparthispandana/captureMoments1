/**
 * Global navigation auth hydration & modal listeners
 */
document.addEventListener("DOMContentLoaded", async () => {
  const navToggle = document.getElementById("cmMobileToggle");
  const navLinks = document.getElementById("cmNavLinks");
  if (navToggle && navLinks) {
    navToggle.addEventListener("click", () => navLinks.classList.toggle("open"));
  }

  const backdrop = document.getElementById("cmModalBackdrop");
  const closeBtn = document.getElementById("cmModalClose");
  if (backdrop) {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) CM.closeModal();
    });
  }
  if (closeBtn) {
    closeBtn.addEventListener("click", CM.closeModal);
  }

  const navActions = document.getElementById("cmNavActions");
  if (!navActions) return;

  const user = await CM.syncSession();
  if (user) {
    const dashUrl = CM.dashboardPathForRole(user.role);
    navActions.innerHTML = `
      <a href="${dashUrl}" class="btn-cm btn-cm-outline btn-cm-sm">
        ${CM.escapeHtml(user.full_name.split(" ")[0])} (${CM.escapeHtml(user.role)})
      </a>
      <button type="button" id="cmNavLogoutBtn" class="btn-cm btn-cm-dark btn-cm-sm">Logout</button>
    `;
    const btn = document.getElementById("cmNavLogoutBtn");
    if (btn) btn.addEventListener("click", () => CM.logout("/"));
  }
});
