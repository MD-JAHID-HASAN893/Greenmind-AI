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

// Confirm destructive actions (event delegation, so it also works after content refreshes)
document.addEventListener("submit", (e) => {
  const form = e.target.closest("form[data-confirm]");
  if (form && !window.confirm(form.dataset.confirm)) e.preventDefault();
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

// Reminder alerts: checks every 30 seconds while GreenMind is open in any tab.
(function reminderAlerts() {
  const url = document.body.dataset.dueUrl;
  if (!url) return;
  const canNotify = "Notification" in window && "serviceWorker" in navigator && window.isSecureContext;
  if (canNotify) navigator.serviceWorker.register("/sw.js").catch(() => {});
  const shown = new Set(JSON.parse(localStorage.getItem("gm-shown") || "[]"));
  const onReminderPage = /^\/(reminders\/|dashboard\/)$/.test(location.pathname);

  // ---- Sound: browsers only allow sound after the user has tapped the page once ----
  let audio = null;
  const soundHint = document.getElementById("sound-hint");
  function unlockAudio() {
    try {
      audio = audio || new (window.AudioContext || window.webkitAudioContext)();
      if (audio.state === "suspended") audio.resume();
      // play a silent blip so mobile browsers treat audio as allowed
      const o = audio.createOscillator(), g = audio.createGain();
      g.gain.value = 0; o.connect(g); g.connect(audio.destination); o.start(); o.stop(audio.currentTime + 0.01);
      sessionStorage.setItem("gm-sound", "1");
      if (soundHint) soundHint.hidden = true;
    } catch (e) { /* no Web Audio */ }
  }
  ["pointerdown", "keydown", "touchstart"].forEach((ev) => document.addEventListener(ev, unlockAudio, { once: true, passive: true }));
  if (soundHint && onReminderPage) soundHint.hidden = false;

  function beep(times = 3) {
    if (!audio || audio.state !== "running") return false;
    for (let i = 0; i < times; i++) {
      const t = audio.currentTime + i * 0.6;
      [0, 0.2].forEach((d) => {
        const o = audio.createOscillator(), g = audio.createGain();
        o.type = "sine"; o.frequency.value = d ? 1175 : 880;
        o.connect(g); g.connect(audio.destination);
        g.gain.setValueAtTime(0.25, t + d);
        g.gain.exponentialRampToValueAtTime(0.001, t + d + 0.18);
        o.start(t + d); o.stop(t + d + 0.2);
      });
    }
    return true;
  }

  // ---- In-page alert that stays until dismissed ----
  function showModal(items) {
    let modal = document.getElementById("due-modal");
    if (!modal) {
      modal = document.createElement("div");
      modal.id = "due-modal";
      modal.className = "due-modal";
      modal.innerHTML = '<div class="due-box" role="alertdialog" aria-live="assertive"><div class="due-bell">⏰</div><h2>Reminder</h2><ul class="list"></ul><div class="row" style="justify-content:center;margin-top:1rem"><a class="btn" href="/reminders/">Open reminders</a><button type="button" class="btn btn-ghost" data-close>OK</button></div></div>';
      modal.querySelector("[data-close]").addEventListener("click", () => modal.remove());
      document.body.appendChild(modal);
    }
    const list = modal.querySelector("ul");
    items.forEach((r) => {
      const li = document.createElement("li");
      li.textContent = `${r.icon} ${r.title} · ${r.plant}`;
      list.appendChild(li);
    });
  }

  async function systemNotification(r) {
    if (!canNotify || Notification.permission !== "granted") return;
    try {
      const reg = await navigator.serviceWorker.ready;
      await reg.showNotification(`${r.icon} ${r.title}`, {
        body: `Time to care for your ${r.plant}`,
        tag: "gm-" + r.key,
        renotify: true,
        requireInteraction: true,
        vibrate: [300, 100, 300, 100, 600],
        icon: "/static/icons/potted-plant.svg",
        badge: "/static/icons/potted-plant.svg",
      });
    } catch (e) { /* not supported */ }
  }

  // Refresh the page content in place (no reload, so sound stays allowed)
  async function refreshContent() {
    try {
      const res = await fetch(location.href, { credentials: "same-origin" });
      const html = new DOMParser().parseFromString(await res.text(), "text/html");
      const fresh = html.querySelector("main.main"), current = document.querySelector("main.main");
      if (fresh && current) { current.innerHTML = fresh.innerHTML; renderStatus(); }
    } catch (e) { /* keep the old content */ }
  }

  async function check() {
    try {
      const res = await fetch(url, { credentials: "same-origin" });
      if (!res.ok) return;
      const data = await res.json();
      const fresh = data.due.filter((r) => !shown.has(r.key));
      if (!fresh.length) return;
      fresh.forEach((r) => shown.add(r.key));
      localStorage.setItem("gm-shown", JSON.stringify([...shown].slice(-200)));
      showModal(fresh);
      if (!beep() && soundHint) soundHint.hidden = false;
      if (navigator.vibrate) navigator.vibrate([300, 100, 300]);
      for (const r of fresh) await systemNotification(r);
      if (onReminderPage) refreshContent();
    } catch (e) { /* offline */ }
  }

  // ---- Web Push: lets the server notify this device even when the site is closed ----
  function csrfToken() {
    const m = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : "";
  }
  function urlBase64ToUint8Array(base64) {
    const padding = "=".repeat((4 - (base64.length % 4)) % 4);
    const raw = atob((base64 + padding).replace(/-/g, "+").replace(/_/g, "/"));
    return Uint8Array.from([...raw].map((c) => c.charCodeAt(0)));
  }
  async function subscribePush() {
    if (!canNotify || !("PushManager" in window) || Notification.permission !== "granted") return false;
    try {
      const info = await (await fetch("/reminders/push/key/", { credentials: "same-origin" })).json();
      if (!info.enabled) return false;
      const reg = await navigator.serviceWorker.ready;
      let sub = await reg.pushManager.getSubscription();
      if (!sub) {
        sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlBase64ToUint8Array(info.publicKey) });
      }
      const res = await fetch("/reminders/push/subscribe/", {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": csrfToken() },
        body: JSON.stringify(sub.toJSON()),
      });
      return res.ok;
    } catch (e) {
      console.warn("Push subscription failed", e);
      return false;
    }
  }

  // ---- Notification status + "Enable notifications" button ----
  function renderStatus() {
    const perm = canNotify ? Notification.permission : "unsupported";
    document.querySelectorAll("#enable-notifications").forEach((b) => (b.hidden = perm !== "default"));
    const statusEl = document.getElementById("notification-status");
    if (!statusEl) return;
    statusEl.dataset.state = perm;
    statusEl.textContent = {
      granted: "🔔 Notifications are on for this device. You'll get a notification when a reminder is due, even when GreenMind is closed. While the site is open you'll also get a popup and a sound.",
      default: "🔕 Notifications are off. Tap 'Enable notifications' to get alerts on this device.",
      denied: "🔕 Notifications are blocked for this site. Tap the lock icon in the address bar → Permissions → Notifications → Allow, then reload. You'll still get the popup and sound while this page is open.",
      unsupported: "This browser can't show notifications here (they need https). You'll still get the popup and sound while this page is open.",
    }[perm];
  }

  document.addEventListener("click", async (e) => {
    if (!e.target.closest("#enable-notifications")) return;
    const result = await Notification.requestPermission();
    renderStatus();
    if (result === "granted") {
      subscribePush();
      try {
        const reg = await navigator.serviceWorker.ready;
        reg.showNotification("🔔 GreenMind notifications are on", { body: "You'll be alerted when a plant reminder is due.", tag: "gm-test", icon: "/static/icons/potted-plant.svg" });
      } catch (err) { /* ignore */ }
    }
    check();
  });

  renderStatus();
  subscribePush(); // keep this device registered (does nothing until notifications are allowed)
  check();
  setInterval(check, 30 * 1000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) check(); });
})();

// Profile picture: show the chosen photo before saving
document.querySelectorAll("[data-avatar-field]").forEach((field) => {
  const input = field.querySelector("input[type=file]");
  const avatar = field.querySelector(".avatar");
  if (!input || !avatar) return;
  input.addEventListener("change", () => {
    const file = input.files && input.files[0];
    if (!file || !file.type.startsWith("image/")) return;
    let img = avatar.querySelector("img");
    if (!img) { avatar.textContent = ""; img = document.createElement("img"); img.alt = ""; avatar.appendChild(img); }
    img.src = URL.createObjectURL(file);
  });
});

// Theme switch: Light / Dark / System, saved in this browser
(function () {
  const root = document.documentElement;
  const meta = document.querySelector('meta[name="theme-color"]');
  const dark = window.matchMedia("(prefers-color-scheme: dark)");
  const saved = () => { try { return localStorage.getItem("gm-theme") || "system"; } catch (e) { return "system"; } };

  function apply(choice) {
    if (choice === "dark" || choice === "light") root.dataset.theme = choice;
    else delete root.dataset.theme;
    const isDark = choice === "dark" || (choice === "system" && dark.matches);
    if (meta) meta.content = isDark ? "#151c17" : "#2e7d32";
    document.querySelectorAll("[data-theme-switch] button").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.dataset.themeValue === choice));
    });
    // Quick toggle buttons (sidebar + mobile top bar) offer the opposite theme
    document.querySelectorAll("[data-theme-icon]").forEach((el) => { el.textContent = isDark ? "☀️" : "🌙"; });
    document.querySelectorAll("[data-theme-text]").forEach((el) => { el.textContent = isDark ? "Light mode" : "Dark mode"; });
    document.querySelectorAll("[data-theme-toggle]").forEach((b) => {
      b.setAttribute("aria-label", isDark ? "Light mode" : "Dark mode");
    });
  }

  function save(choice) {
    try {
      if (choice === "system") localStorage.removeItem("gm-theme");
      else localStorage.setItem("gm-theme", choice);
    } catch (e) {}
    apply(choice);
  }

  document.querySelectorAll("[data-theme-toggle]").forEach((b) => {
    b.addEventListener("click", () => {
      const current = saved();
      const isDark = current === "dark" || (current === "system" && dark.matches);
      save(isDark ? "light" : "dark");
    });
  });

  document.querySelectorAll("[data-theme-switch] button").forEach((b) => {
    b.addEventListener("click", () => save(b.dataset.themeValue));
  });
  dark.addEventListener("change", () => apply(saved()));
  apply(saved());
})();
