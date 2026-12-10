"""End-to-end tests for GreenMind AI. Gemini calls are mocked, so no API key is needed."""

import io
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from chatbot.models import ChatMessage
from core import ai
from plants.models import CareReport, DiseaseScan, Identification
from reminders.models import Reminder
from support.models import Feedback, SupportTicket

User = get_user_model()


def photo(name="leaf.png", color=(40, 140, 60)):
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return SimpleUploadedFile(name, buf.getvalue(), content_type="image/png")


@override_settings(GEMINI_API_KEY="test-key")
class GreenMindTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("jahid", "jahid@example.com", "S3cure-pass-123", first_name="Jahid")
        self.client.force_login(self.user)

    # ---- auth --------------------------------------------------------
    def test_register_and_login_with_email(self):
        self.client.logout()
        r = self.client.post(reverse("accounts:register"), {
            "first_name": "Test User", "username": "tester", "email": "t@example.com",
            "password1": "Green-mind-2026!", "password2": "Green-mind-2026!",
        })
        self.assertRedirects(r, reverse("core:dashboard"))
        self.assertTrue(User.objects.get(username="tester").profile)
        self.client.logout()
        r = self.client.post(reverse("accounts:login"), {"username": "t@example.com", "password": "Green-mind-2026!"})
        self.assertRedirects(r, reverse("core:dashboard"))

    def test_pages_require_login(self):
        self.client.logout()
        r = self.client.get(reverse("plants:identify"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(reverse("accounts:login"), r.url)

    def test_all_pages_render(self):
        Identification.objects.create(user=self.user, plant_name="Rose", confidence=80)
        DiseaseScan.objects.create(user=self.user, disease_name="Healthy Plant", is_healthy=True)
        CareReport.objects.create(user=self.user, plant_name="Rose", health_score=80)
        Reminder.objects.create(user=self.user, plant_name="Rose", title="Water", scheduled_at=timezone.now())
        for name in ["core:dashboard", "plants:identify", "plants:disease", "plants:report_new", "plants:report_list",
                     "plants:history", "chatbot:chat", "reminders:list", "reminders:new", "nursery:nearby",
                     "accounts:profile", "accounts:password", "support:feedback", "support:tickets",
                     "support:announcements", "core:about"]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    # ---- AI features (mocked) ------------------------------------------
    def test_identify_saves_result(self):
        fake = ai.IdentifyResult(plant_name="Money Plant", scientific_name="Epipremnum aureum", confidence=91,
                                 description="Heart-shaped leaves.", care_tips="Bright indirect light.", is_healthy=True)
        with mock.patch("core.ai.identify_plant", return_value=fake) as m:
            r = self.client.post(reverse("plants:identify"), {"photo": photo()})
        m.assert_called_once()
        item = Identification.objects.get()
        self.assertRedirects(r, item.get_absolute_url())
        self.assertEqual(item.plant_name, "Money Plant")
        self.assertTrue(item.image.startswith("data:image/jpeg;base64,"))
        self.assertContains(self.client.get(item.get_absolute_url()), "Epipremnum aureum")

    def test_identify_shows_ai_error(self):
        with mock.patch("core.ai.identify_plant", side_effect=ai.AIError("AI usage limit reached.")):
            r = self.client.post(reverse("plants:identify"), {"photo": photo()})
        self.assertContains(r, "AI usage limit reached.")
        self.assertFalse(Identification.objects.exists())

    def test_rejects_non_image(self):
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        r = self.client.post(reverse("plants:identify"), {"photo": bad})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Identification.objects.exists())

    def test_disease_scan(self):
        fake = ai.DiseaseResult(disease_name="Leaf Spot", confidence=78, description="Brown spots.",
                                symptoms="Brown spots\nYellow halo", treatment="- Remove leaves\n- Improve airflow",
                                prevention="Water at the base", is_healthy=False)
        with mock.patch("core.ai.detect_disease", return_value=fake):
            r = self.client.post(reverse("plants:disease"), {"photo": photo()})
        scan = DiseaseScan.objects.get()
        self.assertRedirects(r, scan.get_absolute_url())
        self.assertEqual(scan.treatment_list, ["Remove leaves", "Improve airflow"])

    def test_care_report(self):
        fake = ai.CareReportResult(
            plant_name="Snake Plant", scientific_name="Dracaena trifasciata", category="Houseplant",
            identification_confidence=88, health_status="Healthy", health_score=92, overview="Hardy plant.",
            sunlight="Low to bright indirect", watering="Every 2-3 weeks", soil="Well-draining", temperature="18-30°C",
            humidity="Average", fertilizer="Monthly in summer", symptoms=[], recommendations=["Avoid overwatering"],
            care_schedule=[ai.CareTask(title="Water", description="Soak and drain", frequency="Every 2 weeks")],
        )
        with mock.patch("core.ai.generate_care_report", return_value=fake) as m:
            r = self.client.post(reverse("plants:report_new"), {"photo": photo(), "plant_hint": "snake plant"})
        self.assertEqual(m.call_args.args[2], "snake plant")
        report = CareReport.objects.get()
        self.assertRedirects(r, report.get_absolute_url())
        self.assertContains(self.client.get(report.get_absolute_url()), "Every 2 weeks")

    def test_chat_json(self):
        with mock.patch("core.ai.chat_reply", return_value="Water it weekly.") as m:
            r = self.client.post(reverse("chatbot:send"), {"message": "How to water?"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(r.json(), {"reply": "Water it weekly."})
        self.assertEqual(m.call_args.args[0], [])
        self.assertEqual(ChatMessage.objects.count(), 2)
        with mock.patch("core.ai.chat_reply", return_value="Sure.") as m:
            self.client.post(reverse("chatbot:send"), {"message": "And light?"}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(m.call_args.args[0], [("user", "How to water?"), ("model", "Water it weekly.")])
        self.client.post(reverse("chatbot:clear"))
        self.assertFalse(ChatMessage.objects.exists())

    @override_settings(GEMINI_API_KEY="")
    def test_missing_key_message(self):
        with self.assertRaisesMessage(ai.AIError, "GEMINI_API_KEY"):
            ai.chat_reply([], "hi")

    # ---- other features -----------------------------------------------
    def test_reminders(self):
        when = (timezone.now() - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("reminders:new"), {"plant_name": "Rose", "title": "Water rose", "type": "watering",
                                                    "scheduled_at": when, "repeat": "daily", "is_enabled": "on"})
        rem = Reminder.objects.get()
        self.assertTrue(rem.is_due)
        self.assertEqual(self.client.get(reverse("reminders:due_json")).json()["due"][0]["title"], "Water rose")
        self.client.post(reverse("reminders:complete", args=[rem.pk]))
        rem.refresh_from_db()
        self.assertFalse(rem.is_completed)
        self.assertGreater(rem.scheduled_at, timezone.now())

    def test_users_cannot_see_others_records(self):
        other = User.objects.create_user("other", "o@example.com", "S3cure-pass-123")
        item = Identification.objects.create(user=other, plant_name="Secret")
        self.assertEqual(self.client.get(item.get_absolute_url()).status_code, 404)
        self.client.post(reverse("plants:delete", args=["identification", item.pk]))
        self.assertTrue(Identification.objects.filter(pk=item.pk).exists())

    def test_feedback_and_ticket(self):
        self.client.post(reverse("support:feedback"), {"rating": 5, "category": "general", "message": "Great app"})
        self.client.post(reverse("support:tickets"), {"subject": "Help", "message": "Login issue"})
        self.assertEqual(Feedback.objects.count(), 1)
        self.assertEqual(SupportTicket.objects.count(), 1)
