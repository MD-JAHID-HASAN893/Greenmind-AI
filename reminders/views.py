import hmac
import json

from django.conf import settings
from django.contrib import messages
from django.views.decorators.csrf import csrf_exempt
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ReminderForm
from . import push
from .models import PushSubscription, Reminder


@login_required
def reminder_list(request):
    qs = Reminder.objects.filter(user=request.user)
    now = timezone.now()
    context = {
        "due": [r for r in qs if r.is_due],
        "upcoming": qs.filter(is_completed=False, scheduled_at__gt=now),
        "completed": qs.filter(is_completed=True)[:20],
    }
    return render(request, "reminders/list.html", context)


@login_required
def reminder_form(request, pk=None):
    instance = get_object_or_404(Reminder, pk=pk, user=request.user) if pk else None
    initial = {}
    if instance is None:
        initial = {"plant_name": request.GET.get("plant", ""), "title": request.GET.get("title", "")}
    form = ReminderForm(request.POST or None, instance=instance, initial=initial)
    if request.method == "POST" and form.is_valid():
        reminder = form.save(commit=False)
        reminder.user = request.user
        if "scheduled_at" in form.changed_data:
            reminder.notified_at = None  # new time -> notify again
        reminder.save()
        messages.success(request, "Reminder saved.")
        return redirect("reminders:list")
    return render(request, "reminders/form.html", {"form": form, "instance": instance})


@login_required
@require_POST
def complete(request, pk):
    reminder = get_object_or_404(Reminder, pk=pk, user=request.user)
    reminder.complete()
    messages.success(request, f"Nice! '{reminder.title}' marked done.")
    return redirect(request.POST.get("next") or "reminders:list")


@login_required
@require_POST
def delete(request, pk):
    get_object_or_404(Reminder, pk=pk, user=request.user).delete()
    messages.success(request, "Reminder deleted.")
    return redirect("reminders:list")


@login_required
def due_json(request):
    """Used by the browser to show notifications for reminders that are due."""
    due = [
        {"id": r.id, "key": f"{r.id}-{int(r.scheduled_at.timestamp())}", "title": r.title, "plant": r.plant_name, "icon": r.icon}
        for r in Reminder.objects.filter(
            user=request.user, is_completed=False, is_enabled=True, scheduled_at__lte=timezone.now()
        )[:10]
    ]
    return JsonResponse({"due": due})


# ------------------------------------------------------------
# Web Push
# ------------------------------------------------------------

@login_required
def push_key(request):
    return JsonResponse({"enabled": push.push_enabled(), "publicKey": settings.VAPID_PUBLIC_KEY})


@login_required
@require_POST
def push_subscribe(request):
    try:
        data = json.loads(request.body)
        endpoint = data["endpoint"]
        keys = data["keys"]
        if not endpoint.startswith("https://"):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "Invalid subscription"}, status=400)
    PushSubscription.objects.update_or_create(
        endpoint=endpoint[:1000],
        defaults={
            "user": request.user,
            "p256dh": keys.get("p256dh", "")[:255],
            "auth": keys.get("auth", "")[:255],
            "user_agent": request.headers.get("User-Agent", "")[:300],
        },
    )
    return JsonResponse({"ok": True})


@login_required
@require_POST
def push_unsubscribe(request):
    try:
        endpoint = json.loads(request.body)["endpoint"]
    except (ValueError, KeyError, TypeError):
        return JsonResponse({"error": "Invalid request"}, status=400)
    PushSubscription.objects.filter(user=request.user, endpoint=endpoint).delete()
    return JsonResponse({"ok": True})


@csrf_exempt
def cron(request):
    """Called every few minutes by cron-job.org: /reminders/cron/?token=CRON_SECRET"""
    token = request.GET.get("token", "")
    if not settings.CRON_SECRET or not hmac.compare_digest(token, settings.CRON_SECRET):
        return JsonResponse({"error": "Forbidden"}, status=403)
    return JsonResponse(push.send_due_reminders())
