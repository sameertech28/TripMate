/* TripMate UI interactions (role segmented selector, password toggle, profile chips, mobile drawer) */

document.addEventListener("DOMContentLoaded", () => {
  // Role segmented selector on Register page
  const roleButtons = document.querySelectorAll("[data-role-option]");
  const roleInput = document.getElementById("id_role");
  if (roleButtons.length && roleInput) {
    roleButtons.forEach((btn) => {
      btn.addEventListener("click", () => {
        const selected = btn.getAttribute("data-role-option");
        if (!selected) return;
        roleInput.value = selected;
        roleButtons.forEach((b) => {
          const isMatch = b.getAttribute("data-role-option") === selected;
          b.classList.toggle("is-selected", isMatch);
          b.setAttribute("aria-pressed", isMatch ? "true" : "false");
        });
      });
    });
  }

  // Password visibility toggle
  document.querySelectorAll("[data-toggle-password]").forEach((toggleBtn) => {
    toggleBtn.addEventListener("click", () => {
      const targetId = toggleBtn.getAttribute("data-toggle-password");
      const input = targetId ? document.getElementById(targetId) : null;
      if (!input) return;
      const showing = input.getAttribute("type") === "text";
      input.setAttribute("type", showing ? "password" : "text");
      toggleBtn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    });
  });

  // Interest chip pill checkboxes on Profile page
  document.querySelectorAll("[data-chip-toggle] input[type='checkbox']").forEach((checkbox) => {
    const label = checkbox.closest("[data-chip-toggle]");
    if (!label) return;
    checkbox.addEventListener("change", () => {
      label.classList.toggle("is-selected", checkbox.checked);
    });
  });

  // Edit profile button focuses Full name field smoothly
  const editFocusBtn = document.querySelector("[data-edit-profile-focus]");
  const fullNameInput = document.getElementById("id_full_name");
  if (editFocusBtn && fullNameInput) {
    editFocusBtn.addEventListener("click", () => {
      fullNameInput.scrollIntoView({ behavior: "smooth", block: "center" });
      fullNameInput.focus();
    });
  }

  // Mobile sidebar drawer toggle
  const menuBtn = document.querySelector("[data-sidebar-toggle]");
  const sidebar = document.querySelector(".tm-sidebar");
  if (menuBtn && sidebar) {
    menuBtn.addEventListener("click", () => {
      sidebar.classList.toggle("is-open");
    });
    document.addEventListener("click", (event) => {
      if (
        sidebar.classList.contains("is-open") &&
        !sidebar.contains(event.target) &&
        !menuBtn.contains(event.target)
      ) {
        sidebar.classList.remove("is-open");
      }
    });
  }
});
