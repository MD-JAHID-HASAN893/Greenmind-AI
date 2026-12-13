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

    def test_profile_picture_upload_and_remove(self):
        url = reverse("accounts:profile")
        base = {"u-first_name": "Jahid", "u-email": "jahid@example.com", "p-experience": "beginner"}
        big = io.BytesIO()
        Image.new("RGB", (800, 400), (200, 50, 50)).save(big, format="JPEG")
        r = self.client.post(url, {**base, "a-photo": SimpleUploadedFile("me.jpg", big.getvalue(), content_type="image/jpeg")})
        self.assertRedirects(r, url)
        self.user.profile.refresh_from_db()
        avatar = self.user.profile.avatar
        self.assertTrue(avatar.startswith("data:image/jpeg;base64,"))
        import base64
        with Image.open(io.BytesIO(base64.b64decode(avatar.split(",", 1)[1]))) as img:
            self.assertEqual(img.size, (256, 256))
        self.assertContains(self.client.get(url), avatar[:60])

        # Saving other fields without a new photo keeps the picture
        self.client.post(url, {**base, "p-location": "Dhaka"})
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.avatar, avatar)

        r = self.client.post(url, {**base, "a-photo": SimpleUploadedFile("x.png", b"not an image", content_type="image/png")})
        self.assertEqual(r.status_code, 200)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.avatar, avatar)

        self.client.post(url, {**base, "a-remove": "on"})
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.avatar, "")

    def test_profile_has_theme_switch(self):
        r = self.client.get(reverse("accounts:profile"))
        self.assertContains(r, "data-theme-switch")
        for value in ("light", "dark", "system"):
            self.assertContains(r, f'data-theme-value="{value}"')
        # The saved theme is applied in <head> before the stylesheet loads
        self.assertContains(r, 'localStorage.getItem("gm-theme")')
        # Quick dark mode button on every page (sidebar + mobile top bar)
        self.assertContains(self.client.get(reverse("core:dashboard")), "data-theme-toggle", count=2)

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


@override_settings(GEMINI_API_KEY="test-key", GEMINI_CHAT_MODEL="missing-model", GEMINI_FALLBACK_MODELS=["good-model"])
class ModelFallbackTests(TestCase):
    def test_falls_back_when_model_not_found(self):
        from google.genai import errors

        calls = []

        def fake_generate(model, **kwargs):
            calls.append(model)
            if model == "missing-model":
                raise errors.ClientError(404, {"error": {"message": "not found", "status": "NOT_FOUND"}})
            return mock.Mock(text="Hello!")

        client = mock.Mock()
        client.models.generate_content.side_effect = lambda model, **kw: fake_generate(model, **kw)
        with mock.patch("core.ai._client", return_value=client):
            self.assertEqual(ai.chat_reply([], "hi"), "Hello!")
        self.assertEqual(calls, ["missing-model", "good-model"])

    @override_settings(GEMINI_FALLBACK_MODELS=["busy-model", "good-model"], GEMINI_RETRIES_PER_MODEL=2)
    def test_retries_and_falls_back_when_model_busy(self):
        from google.genai import errors

        calls = []

        def fake_generate(model, **kwargs):
            calls.append(model)
            if model != "good-model":
                raise errors.ServerError(503, {"error": {"message": "high demand", "status": "UNAVAILABLE"}})
            return mock.Mock(text="Hi!")

        client = mock.Mock()
        client.models.generate_content.side_effect = lambda model, **kw: fake_generate(model, **kw)
        with mock.patch("core.ai._client", return_value=client), mock.patch("core.ai.time.sleep") as sleep:
            self.assertEqual(ai.chat_reply([], "hi"), "Hi!")
        self.assertEqual(calls, ["missing-model", "missing-model", "busy-model", "busy-model", "good-model"])
        self.assertEqual(sleep.call_count, 2)

    @override_settings(GEMINI_FALLBACK_MODELS=[], GEMINI_RETRIES_PER_MODEL=1, DEBUG=True)
    def test_busy_message_is_friendly(self):
        from google.genai import errors

        client = mock.Mock()
        client.models.generate_content.side_effect = errors.ServerError(503, {"error": {"message": "high demand"}})
        with mock.patch("core.ai._client", return_value=client):
            with self.assertRaises(ai.AIError) as ctx:
                ai.chat_reply([], "hi")
        self.assertIn("very busy", str(ctx.exception))
        self.assertNotIn("Details", str(ctx.exception))


class NurserySearchTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()
        patcher = mock.patch("nursery.services.time.sleep")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.user = User.objects.create_user("n", "n@example.com", "S3cure-pass-123")
        self.client.force_login(self.user)

    def fake_http(self, url, data=None, timeout=25):
        if "nominatim" in url:
            return [{"lat": "23.8759", "lon": "90.3795", "display_name": "Uttara, Dhaka, Bangladesh"}]
        if "around%3A2000" in data.decode():  # nothing within 2 km
            return {"elements": []}
        return {"elements": [
            {"type": "node", "lat": 23.90, "lon": 90.40, "tags": {"name": "Green Leaf Nursery", "landuse": "plant_nursery"}},
            {"type": "way", "center": {"lat": 23.88, "lon": 90.38}, "tags": {"name": "Uttara Bonsai", "shop": "plants"}},
            {"type": "node", "lat": 23.88, "lon": 90.38, "tags": {"shop": "plants"}},  # no name -> skipped
        ]}

    def test_address_search_uses_chosen_radius_and_sorts(self):
        with mock.patch("nursery.services._http", side_effect=self.fake_http):
            r = self.client.get(reverse("nursery:search"), {"q": "Uttara, Dhaka", "radius": "2"})
            self.assertEqual(r.json()["nurseries"], [])  # no silent widening
            r = self.client.get(reverse("nursery:search"), {"q": "Uttara, Dhaka", "radius": "5"})
            self.assertEqual(self.client.get(reverse("nursery:search"), {"q": "x", "radius": "7"}).status_code, 400)
        data = r.json()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(data["radius_km"], 5)
        self.assertEqual([n["name"] for n in data["nurseries"]], ["Uttara Bonsai", "Green Leaf Nursery"])
        self.assertLess(data["nurseries"][0]["km"], data["nurseries"][1]["km"])

    def test_location_search_and_errors(self):
        import urllib.error

        with mock.patch("nursery.services._http", side_effect=self.fake_http):
            r = self.client.get(reverse("nursery:search"), {"lat": "23.87", "lon": "90.39", "radius": "10"})
        self.assertEqual(len(r.json()["nurseries"]), 2)
        self.assertEqual(self.client.get(reverse("nursery:search"), {"lat": "x", "lon": "1"}).status_code, 400)
        from django.core.cache import cache

        cache.clear()
        with mock.patch("nursery.services._http", side_effect=urllib.error.URLError("down")):
            r = self.client.get(reverse("nursery:search"), {"lat": "23.87", "lon": "90.39"})
        self.assertEqual(r.status_code, 502)
        self.assertIn("busy", r.json()["error"])


class ReminderTimezoneTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("tz", "tz@example.com", "S3cure-pass-123")
        self.client.force_login(self.user)

    def test_time_is_read_in_browser_timezone(self):
        from datetime import datetime, timezone as dt_tz

        self.client.cookies["tz"] = "Asia/Dhaka"
        self.client.post(reverse("reminders:new"), {"plant_name": "Rose", "title": "A", "type": "watering",
                                                    "scheduled_at": "2026-12-12T08:00", "repeat": "none", "is_enabled": "on"})
        self.client.cookies["tz"] = "Europe/London"
        self.client.post(reverse("reminders:new"), {"plant_name": "Rose", "title": "B", "type": "watering",
                                                    "scheduled_at": "2026-12-12T08:00", "repeat": "none", "is_enabled": "on"})
        a, b = Reminder.objects.get(title="A"), Reminder.objects.get(title="B")
        self.assertEqual(a.scheduled_at, datetime(2026, 12, 12, 2, 0, tzinfo=dt_tz.utc))
        self.assertEqual(b.scheduled_at, datetime(2026, 12, 12, 8, 0, tzinfo=dt_tz.utc))

    def test_bad_timezone_cookie_is_ignored(self):
        self.client.cookies["tz"] = "Not/AZone"
        self.assertEqual(self.client.get(reverse("reminders:list")).status_code, 200)

    def test_service_worker(self):
        r = self.client.get("/sw.js")
        self.assertEqual(r["Content-Type"], "application/javascript")
        self.assertEqual(r["Service-Worker-Allowed"], "/")


@override_settings(VAPID_PUBLIC_KEY="pub", VAPID_PRIVATE_KEY="priv", CRON_SECRET="s3cret")
class WebPushTests(TestCase):
    def setUp(self):
        from reminders.models import PushSubscription

        self.PushSubscription = PushSubscription
        self.user = User.objects.create_user("p", "p@example.com", "S3cure-pass-123")
        self.client.force_login(self.user)

    def subscribe(self, endpoint="https://fcm.googleapis.com/fcm/send/abc"):
        import json

        return self.client.post(reverse("reminders:push_subscribe"), json.dumps(
            {"endpoint": endpoint, "keys": {"p256dh": "k", "auth": "a"}}), content_type="application/json")

    def test_subscribe_is_idempotent(self):
        self.assertEqual(self.subscribe().status_code, 200)
        self.subscribe()
        self.assertEqual(self.PushSubscription.objects.count(), 1)
        self.assertEqual(self.client.get(reverse("reminders:push_key")).json(), {"enabled": True, "publicKey": "pub"})

    def test_cron_requires_token(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("reminders:cron")).status_code, 403)
        self.assertEqual(self.client.get(reverse("reminders:cron"), {"token": "wrong"}).status_code, 403)

    def test_cron_sends_once_and_drops_dead_devices(self):
        from pywebpush import WebPushException

        self.subscribe("https://push.example/alive")
        self.subscribe("https://push.example/gone")
        rem = Reminder.objects.create(user=self.user, plant_name="Rose", title="Water",
                                      scheduled_at=timezone.now() - timedelta(minutes=1), repeat="daily")
        Reminder.objects.create(user=self.user, plant_name="Rose", title="Later",
                                scheduled_at=timezone.now() + timedelta(hours=1))

        def fake_webpush(subscription_info, **kw):
            if subscription_info["endpoint"].endswith("gone"):
                raise WebPushException("gone", response=mock.Mock(status_code=410))

        self.client.logout()
        with mock.patch("pywebpush.webpush", side_effect=fake_webpush) as wp:
            r = self.client.get(reverse("reminders:cron"), {"token": "s3cret"}).json()
            self.assertEqual(r, {"ok": True, "reminders": 1, "sent": 1})
            self.assertEqual(wp.call_count, 2)
            again = self.client.get(reverse("reminders:cron"), {"token": "s3cret"}).json()
        self.assertEqual(again["reminders"], 0)  # not sent twice
        self.assertEqual(self.PushSubscription.objects.count(), 1)  # dead device removed
        rem.refresh_from_db()
        self.assertIsNotNone(rem.notified_at)
        rem.complete()  # repeating reminder: next occurrence must notify again
        rem.refresh_from_db()
        self.assertIsNone(rem.notified_at)
