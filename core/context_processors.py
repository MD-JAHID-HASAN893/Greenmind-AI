from django.conf import settings


def site(request):
    return {
        "SITE_NAME": "GreenMind AI",
        "AI_CONFIGURED": bool(settings.GEMINI_API_KEY),
    }
