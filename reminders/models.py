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

    ICONS = {"watering": "💧", "fertilizing": "🧪", "sunlight": "☀️", "treatment": "🩺", "custom": "🔔"}

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reminders")
    plant_name = models.CharField(max_length=120)
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.WATERING)
    scheduled_at = models.DateTimeField()
    repeat = models.CharField(max_length=10, choices=Repeat.choices, default=Repeat.NONE)
    is_completed = models.BooleanField(default=False)
    is_enabled = models.BooleanField(default=True)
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
        self.save()
