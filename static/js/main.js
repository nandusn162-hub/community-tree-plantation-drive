document.addEventListener("DOMContentLoaded", () => {
  // Mobile sidebar toggle
  const toggleBtn = document.getElementById("sidebarToggle");
  const sidebar = document.getElementById("appSidebar");
  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener("click", () => {
      sidebar.classList.toggle("open");
    });
    document.addEventListener("click", (e) => {
      if (
        sidebar.classList.contains("open") &&
        !sidebar.contains(e.target) &&
        !toggleBtn.contains(e.target)
      ) {
        sidebar.classList.remove("open");
      }
    });
  }

  // Flash message close buttons
  document.querySelectorAll(".flash-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      const flash = btn.closest(".flash");
      if (flash) flash.remove();
    });
  });

  // Confirmation dialogs for sensitive actions
  document.querySelectorAll("[data-confirm]").forEach((el) => {
    el.addEventListener("click", (e) => {
      const msg = el.getAttribute("data-confirm");
      if (msg && !window.confirm(msg)) {
        e.preventDefault();
      }
    });
  });

  // Modal helpers
  document.querySelectorAll("[data-open-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const modalId = btn.getAttribute("data-open-modal");
      const modal = document.getElementById(modalId);
      if (!modal) return;
      // Optional sapling attribute forwarding
      const saplingId = btn.getAttribute("data-sapling-id");
      const saplingCode = btn.getAttribute("data-sapling-code");
      const alertType = btn.getAttribute("data-alert-type");
      if (saplingId) {
        const input = modal.querySelector('input[name="sapling_id"], input[name="original_sapling_id"]');
        if (input) input.value = saplingId;
      }
      if (saplingCode) {
        const label = modal.querySelector("[data-modal-sapling-code]");
        if (label) label.textContent = saplingCode;
      }
      if (alertType) {
        const typeInput = modal.querySelector('input[name="alert_type"]');
        if (typeInput) typeInput.value = alertType;
      }
      modal.classList.add("open");
    });
  });

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const modal = btn.closest(".modal-backdrop");
      if (modal) modal.classList.remove("open");
    });
  });

  document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop) backdrop.classList.remove("open");
    });
  });
});

function fillDemoLogin(identifier, password) {
  const idInput = document.getElementById("loginIdentifier");
  const pwInput = document.getElementById("loginPassword");
  if (idInput && pwInput) {
    idInput.value = identifier;
    pwInput.value = password;
  }
}
