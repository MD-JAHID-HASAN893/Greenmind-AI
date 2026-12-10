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
