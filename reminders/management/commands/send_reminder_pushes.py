"""Send push notifications for due reminders (same as the /reminders/cron/ URL)."""

from django.core.management.base import BaseCommand

from reminders.push import send_due_reminders


class Command(BaseCommand):
    help = "Send Web Push notifications for reminders that are due."

    def handle(self, *args, **options):
        self.stdout.write(str(send_due_reminders()))
