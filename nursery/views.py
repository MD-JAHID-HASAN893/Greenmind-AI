from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

from . import services


@login_required
def nearby(request):
    """Map page: type an address or use your location to see nurseries."""
    return render(request, "nursery/nearby.html")


@login_required
def search(request):
    """JSON: /nurseries/search/?q=Uttara, Dhaka&radius=5   or   ?lat=23.87&lon=90.39&radius=5"""
    try:
        radius = int(request.GET.get("radius", "5"))
        if request.GET.get("lat") and request.GET.get("lon"):
            lat, lon = float(request.GET["lat"]), float(request.GET["lon"])
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError
            result = services.search(lat=lat, lon=lon, radius_km=radius)
        else:
            result = services.search(address=request.GET.get("q", ""), radius_km=radius)
    except ValueError:
        return JsonResponse({"error": "Invalid location or distance."}, status=400)
    except services.NurseryServiceError as exc:
        return JsonResponse({"error": str(exc)}, status=502)
    return JsonResponse(result)
