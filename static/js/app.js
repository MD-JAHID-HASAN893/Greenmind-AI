// GreenMind AI — small helpers (no framework needed)

// Photo preview for upload boxes
document.querySelectorAll(".upload").forEach((box) => {
  const input = box.querySelector("input[type=file]");
  const img = box.querySelector("img.preview");
  if (!input || !img) return;
  input.addEventListener("change", () => {
    const file = input.files && input.files[0];
    if (!file) return;
    img.src = URL.createObjectURL(file);
    box.classList.add("has-image");
  });
});

// Show a loading overlay while the AI works
document.querySelectorAll("form[data-loading]").forEach((form) => {
  form.addEventListener("submit", () => {
    const overlay = document.getElementById("loading");
    if (overlay) {
      overlay.querySelector(".msg").textContent = form.dataset.loading;
      overlay.classList.add("show");
    }
    form.querySelectorAll("button[type=submit]").forEach((b) => (b.disabled = true));
  });
});

// Confirm destructive actions
document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (e) => {
    if (!window.confirm(form.dataset.confirm)) e.preventDefault();
  });
});

// Browser notifications for due reminders (while the site is open)
(function reminderNotifications() {
  const url = document.body.dataset.dueUrl;
  if (!url || !("Notification" in window)) return;
  const shown = new Set(JSON.parse(sessionStorage.getItem("gm-shown") || "[]"));
  async function check() {
    if (Notification.permission !== "granted") return;
    try {
      const res = await fetch(url, { credentials: "same-origin" });
      if (!res.ok) return;
      const data = await res.json();
      data.due.forEach((r) => {
        if (shown.has(r.id)) return;
        new Notification(`${r.icon} ${r.title}`, { body: `Time to care for your ${r.plant}` });
        shown.add(r.id);
      });
      sessionStorage.setItem("gm-shown", JSON.stringify([...shown]));
    } catch (e) { /* offline */ }
  }
  const btn = document.getElementById("enable-notifications");
  if (btn) {
    if (Notification.permission === "default") btn.hidden = false;
    btn.addEventListener("click", async () => {
      await Notification.requestPermission();
      btn.hidden = true;
      check();
    });
  }
  check();
  setInterval(check, 60 * 1000);
})();
