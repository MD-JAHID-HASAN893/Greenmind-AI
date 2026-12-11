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

// Remember the visitor's time zone so reminder times are saved and shown correctly.
(function saveTimezone() {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    if (tz && !document.cookie.split("; ").includes("tz=" + encodeURIComponent(tz))) {
      document.cookie = "tz=" + encodeURIComponent(tz) + "; path=/; max-age=31536000; SameSite=Lax";
    }
  } catch (e) { /* old browser: server default (Asia/Dhaka) is used */ }
})();

// Reminder alerts: checks every minute while GreenMind is open in any tab.
(function reminderAlerts() {
  const url = document.body.dataset.dueUrl;
  if (!url) return;
  const canNotify = "Notification" in window && window.isSecureContext;
  let swReg = null;
  if (canNotify && "serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").then((reg) => (swReg = reg)).catch(() => {});
  }
  const shown = new Set(JSON.parse(localStorage.getItem("gm-shown") || "[]"));

  function beep() {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      [0, 0.35].forEach((t) => {
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.frequency.value = 880; o.connect(g); g.connect(ctx.destination);
        g.gain.setValueAtTime(0.15, ctx.currentTime + t);
        g.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + t + 0.3);
        o.start(ctx.currentTime + t); o.stop(ctx.currentTime + t + 0.3);
      });
    } catch (e) { /* sound not allowed */ }
  }

  function toast(text) {
    const box = document.createElement("div");
    box.className = "toast";
    box.textContent = text;
    const link = document.createElement("a");
    link.href = "/reminders/";
    link.textContent = " Open reminders";
    box.appendChild(link);
    box.addEventListener("click", () => box.remove());
    document.body.appendChild(box);
    setTimeout(() => box.remove(), 15000);
  }

  async function notify(r) {
    const title = `${r.icon} ${r.title}`;
    const body = `Time to care for your ${r.plant}`;
    toast(`${title}: ${body}.`);
    beep();
    if (!canNotify || Notification.permission !== "granted") return;
    try {
      const reg = swReg || (await navigator.serviceWorker.ready);
      await reg.showNotification(title, { body, tag: "gm-" + r.key, icon: "/static/icons/potted-plant.svg" });
    } catch (e) {
      try { new Notification(title, { body }); } catch (e2) { /* not supported */ }
    }
  }

  async function check() {
    try {
      const res = await fetch(url, { credentials: "same-origin" });
      if (!res.ok) return;
      const data = await res.json();
      let fresh = [];
      for (const r of data.due) {
        if (shown.has(r.key)) continue;
        shown.add(r.key);
        fresh.push(r);
        await notify(r);
      }
      localStorage.setItem("gm-shown", JSON.stringify([...shown].slice(-200)));
      // On the reminders list and home page, reload so the reminder moves to "Due now".
      if (fresh.length && /^\/(reminders\/|dashboard\/)$/.test(location.pathname)) {
        sessionStorage.setItem("gm-toast", JSON.stringify(fresh.map((r) => `${r.icon} ${r.title}: Time to care for your ${r.plant}.`)));
        setTimeout(() => location.reload(), 1500);
      }
    } catch (e) { /* offline */ }
  }

  // Notification status + "Enable" button (on pages that have them)
  const btn = document.getElementById("enable-notifications");
  const statusEl = document.getElementById("notification-status");
  function renderStatus() {
    const perm = canNotify ? Notification.permission : "unsupported";
    if (btn) btn.hidden = perm !== "default";
    if (!statusEl) return;
    statusEl.dataset.state = perm;
    statusEl.textContent = {
      granted: "🔔 Notifications are on. You'll get an alert when a reminder is due, as long as GreenMind is open in a browser tab (it can be in the background).",
      default: "🔕 Notifications are off. Click 'Enable notifications' to get an alert when a reminder is due.",
      denied: "🔕 Notifications are blocked for this site. Allow them from the lock icon in the address bar, then reload. You will still see due reminders here and on the home page.",
      unsupported: "This browser can't show notifications here. Due reminders still appear on this page and on the home page.",
    }[perm];
  }
  if (btn) {
    btn.addEventListener("click", async () => {
      await Notification.requestPermission();
      renderStatus();
      check();
    });
  }
  renderStatus();
  // Show the alert again after the automatic reload
  const pending = JSON.parse(sessionStorage.getItem("gm-toast") || "[]");
  sessionStorage.removeItem("gm-toast");
  pending.forEach(toast);
  check();
  setInterval(check, 30 * 1000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
})();
