"""
Check that the Gemini API key and model work.

    python manage.py check_gemini
"""

from django.conf import settings
from django.core.management.base import BaseCommand

from core import ai


class Command(BaseCommand):
    help = "Test the Gemini API key and model used by GreenMind AI."

    def handle(self, *args, **options):
        key = settings.GEMINI_API_KEY
        if not key:
            self.stderr.write(self.style.ERROR(
                "GEMINI_API_KEY is empty. Open the .env file next to manage.py and add:\n"
                "  GEMINI_API_KEY=your-key-here\n"
                "Get a free key at https://aistudio.google.com/apikey"
            ))
            return

        self.stdout.write(f"API key found: {key[:6]}...{key[-4:]} ({len(key)} characters)")
        if not key.startswith("AIza"):
            self.stdout.write(self.style.WARNING(
                "Warning: Gemini keys from AI Studio usually start with 'AIza'. Check that you copied the whole key."
            ))

        self.stdout.write(f"Model: {settings.GEMINI_MODEL} (API {settings.GEMINI_API_VERSION})")

        # 1. List models the key can use
        try:
            names = [
                m.name.removeprefix("models/")
                for m in ai._client().models.list()
                if "generateContent" in (getattr(m, "supported_actions", None) or ["generateContent"])
            ]
            flash = [n for n in names if "flash" in n]
            self.stdout.write(self.style.SUCCESS(f"Key works. {len(names)} models available."))
            if flash:
                self.stdout.write("Flash models you can use: " + ", ".join(sorted(flash)[:12]))
        except Exception as exc:  # noqa: BLE001
            self.stderr.write(self.style.ERROR(f"Could not list models: {ai._classify(exc)}\n  Details: {exc}"))
            return

        # 2. Send a real chat message
        try:
            reply = ai.chat_reply([], "Say hello in one short sentence.")
            self.stdout.write(self.style.SUCCESS(f"Chat works. Gemini says: {reply}"))
        except ai.AIError as exc:
            self.stderr.write(self.style.ERROR(f"Chat failed: {exc}"))
            return

        self.stdout.write(self.style.SUCCESS("All good! AI features should work now. Restart runserver if it was running."))
