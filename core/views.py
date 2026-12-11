from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone

from plants.models import CareReport, DiseaseScan, Identification
from reminders.models import Reminder
from support.models import Announcement


def home(request):
    if request.user.is_authenticated:
        return redirect("core:dashboard")
    return render(request, "core/home.html")


@login_required
def dashboard(request):
    user = request.user
    now = timezone.now()
    reminders = Reminder.objects.filter(user=user, is_completed=False, is_enabled=True)
    context = {
        "recent_plants": Identification.objects.filter(user=user)[:6],
        "recent_scans": DiseaseScan.objects.filter(user=user)[:3],
        "recent_reports": CareReport.objects.filter(user=user)[:3],
        "due_reminders": reminders.filter(scheduled_at__lte=now)[:5],
        "next_reminders": reminders.filter(scheduled_at__gt=now)[:3],
        "announcement": Announcement.objects.filter(is_active=True).first(),
        "counts": {
            "plants": Identification.objects.filter(user=user).count(),
            "scans": DiseaseScan.objects.filter(user=user).count(),
            "reports": CareReport.objects.filter(user=user).count(),
            "reminders": reminders.count(),
        },
    }
    return render(request, "core/dashboard.html", context)


def about(request):
    return render(request, "core/about.html")


SERVICE_WORKER_JS = """
// GreenMind AI service worker: shows reminder notifications (also on Android).
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
// Web Push from the server: arrives even when GreenMind is closed.
self.addEventListener("push", (event) => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; } catch (e) { data = { body: event.data && event.data.text() }; }
  event.waitUntil(
    self.registration.showNotification(data.title || "GreenMind reminder", {
      body: data.body || "A plant reminder is due.",
      tag: data.tag || "gm-push",
      renotify: true,
      requireInteraction: true,
      vibrate: [300, 100, 300, 100, 600],
      icon: "/static/icons/potted-plant.svg",
      badge: "/static/icons/potted-plant.svg",
      data: { url: data.url || "/reminders/" },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((tabs) => {
      for (const tab of tabs) {
        if ("focus" in tab) { tab.navigate("/reminders/"); return tab.focus(); }
      }
      return self.clients.openWindow("/reminders/");
    })
  );
});
"""


def service_worker(request):
    from django.http import HttpResponse

    response = HttpResponse(SERVICE_WORKER_JS, content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response
