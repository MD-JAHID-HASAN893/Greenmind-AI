"""Send Web Push notifications for due reminders (works even when the site is closed)."""

import json
import logging

from django.conf import settings
from django.utils import timezone

from .models import PushSubscription, Reminder

logger = logging.getLogger(__name__)


def push_enabled() -> bool:
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def send_to_user(user, payload: dict) -> int:
    """Send one notification to every device of a user. Returns how many were delivered."""
    from pywebpush import WebPushException, webpush

    sent = 0
    for sub in PushSubscription.objects.filter(user=user):
        try:
            webpush(
                subscription_info=sub.as_webpush_info(),
                data=json.dumps(payload),
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={"sub": settings.VAPID_SUBJECT},
                ttl=60 * 60,
                timeout=10,
            )
            sent += 1
        except WebPushException as exc:
            status = getattr(exc.response, "status_code", None)
            if status in (404, 410):
                sub.delete()  # the browser unsubscribed or the app was removed
            else:
                logger.warning("Web push failed for %s: %s", sub.pk, exc)
        except Exception:  # noqa: BLE001 - never let one device break the loop
            logger.exception("Web push failed for %s", sub.pk)
    return sent


def send_due_reminders() -> dict:
    """Notify every due reminder once. Safe to call as often as you like."""
    if not push_enabled():
        return {"ok": False, "error": "VAPID keys are not set", "sent": 0}

    now = timezone.now()
    due = Reminder.objects.filter(
        is_enabled=True, is_completed=False, scheduled_at__lte=now, notified_at__isnull=True,
        scheduled_at__gte=now - timezone.timedelta(days=2),  # don't flood users with very old reminders
    ).select_related("user")

    reminders = sent = 0
    for reminder in due:
        sent += send_to_user(reminder.user, {
            "title": f"{reminder.icon} {reminder.title}",
            "body": f"Time to care for your {reminder.plant_name}",
            "tag": f"gm-{reminder.pk}-{int(reminder.scheduled_at.timestamp())}",
            "url": "/reminders/",
        })
        reminder.notified_at = now
        reminder.save(update_fields=["notified_at"])
        reminders += 1
    return {"ok": True, "reminders": reminders, "sent": sent}
