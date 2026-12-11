"""Show and read times in each visitor's own time zone (sent by the browser in a cookie)."""

import zoneinfo

from django.utils import timezone


class BrowserTimezoneMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        tzname = request.COOKIES.get("tz", "")
        try:
            timezone.activate(zoneinfo.ZoneInfo(tzname)) if tzname else timezone.deactivate()
        except (zoneinfo.ZoneInfoNotFoundError, ValueError):
            timezone.deactivate()  # fall back to settings.TIME_ZONE (Asia/Dhaka)
        return self.get_response(request)
