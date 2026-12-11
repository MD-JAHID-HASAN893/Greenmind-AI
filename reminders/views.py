from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ReminderForm
from .models import Reminder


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
