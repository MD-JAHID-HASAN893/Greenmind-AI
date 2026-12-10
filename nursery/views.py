from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def nearby(request):
    """Map of nearby nurseries and garden centres (OpenStreetMap data, loaded in the browser)."""
    return render(request, "nursery/nearby.html")
