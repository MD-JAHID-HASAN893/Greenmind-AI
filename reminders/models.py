from django.conf import settings
from django.db import models
from django.utils import timezone


class Reminder(models.Model):
    class Type(models.TextChoices):
        WATERING = "watering", "Watering"
        FERTILIZING = "fertilizing", "Fertilizing"
        SUNLIGHT = "sunlight", "Sunlight"
        TREATMENT = "treatment", "Treatment"
        CUSTOM = "custom", "Custom"

    class Repeat(models.TextChoices):
        NONE = "none", "Does not repeat"
        DAILY = "daily", "Every day"
        WEEKLY = "weekly", "Every week"
        MONTHLY = "monthly", "Every month"

    ICONS = {"watering": "💧", "fertilizing": "🧪", "sunlight": "☀️", "treatment": "💊", "custom": "🔔"}

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reminders")
    plant_name = models.CharField(max_length=120)
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.WATERING)
    scheduled_at = models.DateTimeField()
    repeat = models.CharField(max_length=10, choices=Repeat.choices, default=Repeat.NONE)
    is_completed = models.BooleanField(default=False)
    is_enabled = models.BooleanField(default=True)
    notified_at = models.DateTimeField(null=True, blank=True, editable=False, help_text="When the push notification was sent")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["is_completed", "scheduled_at"]

    def __str__(self):
        return f"{self.title} ({self.plant_name})"

    @property
    def icon(self):
        return self.ICONS.get(self.type, "🔔")

    @property
    def is_due(self):
        return self.is_enabled and not self.is_completed and self.scheduled_at <= timezone.now()

    def complete(self):
        """Mark done; repeating reminders move to their next date instead."""
        from datetime import timedelta

        if self.repeat == self.Repeat.NONE:
            self.is_completed = True
        else:
            now = timezone.now()
            step = {"daily": timedelta(days=1), "weekly": timedelta(weeks=1), "monthly": timedelta(days=30)}[self.repeat]
            nxt = self.scheduled_at
            while nxt <= now:
                nxt += step
            self.scheduled_at = nxt
        self.notified_at = None  # the next occurrence gets its own notification
        self.save()


class PushSubscription(models.Model):
    """A browser/device that agreed to receive push notifications."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_subscriptions")
    endpoint = models.CharField(max_length=1000, unique=True)
    p256dh = models.CharField(max_length=255)
    auth = models.CharField(max_length=255)
    user_agent = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user} · {self.user_agent[:40] or 'browser'}"

    def as_webpush_info(self):
        return {"endpoint": self.endpoint, "keys": {"p256dh": self.p256dh, "auth": self.auth}}
