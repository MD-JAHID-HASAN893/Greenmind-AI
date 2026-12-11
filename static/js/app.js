// GreenMind AI — small helpers (no framework needed)

// Upload boxes: gallery picker, live camera, drag & drop, preview
function setUploadFile(box, file) {
  const input = box.querySelector("input[type=file][name]");
  const img = box.querySelector("img.preview");
  const dt = new DataTransfer();
  dt.items.add(file);
  input.files = dt.files;
  img.src = URL.createObjectURL(file);
  box.classList.add("has-image");
}

const camera = {
  modal: document.getElementById("camera-modal"),
  video: document.getElementById("camera-video"),
  canvas: document.getElementById("camera-canvas"),
  error: document.getElementById("camera-error"),
  stream: null,
  box: null,
  facing: "environment",
  async open(box) {
    this.box = box;
    this.error.hidden = true;
    this.video.hidden = false;
    this.modal.hidden = false;
    try {
      await this.start();
    } catch (e) {
      this.close();
      // No camera access (e.g. insecure http on a phone): use the phone's camera app instead.
      box.querySelector("[data-camera-fallback]").click();
    }
  },
  async start() {
    this.stop();
    this.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: this.facing }, width: { ideal: 1920 }, height: { ideal: 1080 } },
      audio: false,
    });
    this.video.srcObject = this.stream;
  },
  stop() {
    if (this.stream) this.stream.getTracks().forEach((t) => t.stop());
    this.stream = null;
  },
  close() {
    this.stop();
    this.modal.hidden = true;
  },
  snap() {
    const v = this.video;
    if (!v.videoWidth) return;
    this.canvas.width = v.videoWidth;
    this.canvas.height = v.videoHeight;
    this.canvas.getContext("2d").drawImage(v, 0, 0);
    this.canvas.toBlob((blob) => {
      setUploadFile(this.box, new File([blob], "camera-photo.jpg", { type: "image/jpeg" }));
      this.close();
    }, "image/jpeg", 0.92);
  },
};

if (camera.modal) {
  document.getElementById("camera-snap").addEventListener("click", () => camera.snap());
  document.getElementById("camera-close").addEventListener("click", () => camera.close());
  document.getElementById("camera-switch").addEventListener("click", async () => {
    camera.facing = camera.facing === "environment" ? "user" : "environment";
    try { await camera.start(); } catch (e) { /* only one camera */ }
  });
}

document.querySelectorAll("[data-upload]").forEach((box) => {
  const input = box.querySelector("input[type=file][name]");
  const fallback = box.querySelector("[data-camera-fallback]");
  input.addEventListener("change", () => {
    const file = input.files && input.files[0];
    if (!file) return;
    box.querySelector("img.preview").src = URL.createObjectURL(file);
    box.classList.add("has-image");
  });
  fallback.addEventListener("change", () => {
    if (fallback.files && fallback.files[0]) setUploadFile(box, fallback.files[0]);
  });
  box.querySelector("[data-gallery]").addEventListener("click", () => input.click());
  box.querySelector("[data-camera]").addEventListener("click", () => {
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.isSecureContext) camera.open(box);
    else fallback.click();
  });
  box.addEventListener("dragover", (e) => { e.preventDefault(); box.classList.add("dragging"); });
  box.addEventListener("dragleave", () => box.classList.remove("dragging"));
  box.addEventListener("drop", (e) => {
    e.preventDefault();
    box.classList.remove("dragging");
    const file = e.dataTransfer.files && e.dataTransfer.files[0];
    if (file && file.type.startsWith("image/")) setUploadFile(box, file);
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
