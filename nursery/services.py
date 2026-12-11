"""
Find plant nurseries near an address or a point, using free OpenStreetMap services.

Runs on the server (not in the browser), so browser settings, VPNs and CORS
can't break it. Results are cached for an hour.
"""

import hashlib
import json
import logging
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from django.core.cache import cache

logger = logging.getLogger(__name__)

USER_AGENT = "GreenMindAI/1.0 (Django plant care app; nursery search)"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
RADII_KM = [2, 5, 10, 15]  # choices shown on the page
NAME_PATTERN = "nurser|নার্সারি|নার্সারী|bonsai|orchid|horticult|বৃক্ষ|গাছের"
CACHE_SECONDS = 60 * 60


class NurseryServiceError(Exception):
    """A user-friendly error."""


def _http(url: str, data: bytes | None = None, timeout: int = 25) -> dict | list:
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=timeout) as res:  # noqa: S310 - fixed https URLs
        return json.loads(res.read().decode("utf-8"))


# ------------------------------------------------------------
# Geocoding (address -> lat/lon)
# ------------------------------------------------------------

def geocode(address: str) -> dict:
    address = address.strip()[:200]
    if not address:
        raise NurseryServiceError("Please type an address or area.")

    key = "geo:" + hashlib.md5(address.lower().encode()).hexdigest()
    if (hit := cache.get(key)) is not None:
        return hit

    # Try the text as typed, then simpler variants ("uttara sector-10" -> "uttara sector 10" -> "uttara").
    variants = [address, re.sub(r"[-_/]", " ", address)]
    first_word = re.split(r"[\s,\-]+", address)[0]
    if first_word and first_word.lower() != address.lower():
        variants.append(first_word)

    for text in dict.fromkeys(variants):
        for extra in ({}, {"countrycodes": "bd"}):
            params = urllib.parse.urlencode({"q": text, "format": "jsonv2", "limit": 1, **extra})
            try:
                data = _http(f"{NOMINATIM_URL}?{params}", timeout=15)
            except (urllib.error.URLError, TimeoutError, ValueError) as exc:
                logger.warning("Nominatim failed: %s", exc)
                raise NurseryServiceError("Address search is not reachable right now. Please try again.") from exc
            if data:
                place = {
                    "lat": float(data[0]["lat"]),
                    "lon": float(data[0]["lon"]),
                    "label": data[0].get("display_name", text).split(",")[0],
                }
                cache.set(key, place, CACHE_SECONDS * 24)
                return place

    raise NurseryServiceError("Couldn't find that address. Try a nearby area name, e.g. 'Uttara, Dhaka'.")


# ------------------------------------------------------------
# Overpass (nurseries around a point)
# ------------------------------------------------------------

def _overpass(query: str, deadline: float) -> list:
    last = "unknown error"
    body = urllib.parse.urlencode({"data": query}).encode()
    for url in OVERPASS_URLS:
        remaining = deadline - time.monotonic()
        if remaining < 5:
            break
        try:
            data = _http(url, data=body, timeout=min(15, int(remaining)))
            remark = data.get("remark", "")
            if remark and re.search(r"runtime error|timed out|out of memory", remark, re.I):
                last = remark
                continue
            return data.get("elements", [])
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            last = str(exc)
            logger.warning("Overpass mirror %s failed: %s", url, exc)
    raise NurseryServiceError("The nursery map service is busy right now. Please try again in a minute.") from None


def _distance_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _kind(tags: dict) -> str:
    if tags.get("landuse") == "plant_nursery":
        return "Plant nursery"
    if tags.get("shop") == "garden_centre":
        return "Garden centre"
    if tags.get("shop") == "plants":
        return "Plant shop"
    return "Nursery"


# Nominatim queries that find nurseries by OSM tag or by name.
NOMINATIM_QUERIES = ["[shop=garden_centre]", "[landuse=plant_nursery]", "[shop=plants]", "nursery", "নার্সারি"]
# Results from the name search that are not plant nurseries (e.g. "nursery school").
NOT_NURSERY_CATEGORIES = {"amenity", "building", "office", "highway", "place", "boundary", "railway"}


def _nominatim_nurseries(lat: float, lon: float, radius_km: int, deadline: float) -> list[dict]:
    dlat = radius_km / 111.0
    dlon = radius_km / (111.0 * max(0.2, math.cos(math.radians(lat))))
    viewbox = f"{lon - dlon},{lat + dlat},{lon + dlon},{lat - dlat}"
    found, failures = [], 0
    for i, q in enumerate(NOMINATIM_QUERIES):
        if time.monotonic() > deadline - 3:
            break
        if i:
            time.sleep(1.0)  # Nominatim usage policy: max 1 request per second
        params = urllib.parse.urlencode(
            {"q": q, "format": "jsonv2", "limit": 40, "viewbox": viewbox, "bounded": 1}
        )
        try:
            rows = _http(f"{NOMINATIM_URL}?{params}", timeout=15)
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            logger.warning("Nominatim nursery search failed: %s", exc)
            failures += 1
            continue
        for row in rows:
            category, kind = row.get("category", ""), row.get("type", "")
            if category in NOT_NURSERY_CATEGORIES or kind == "kindergarten":
                continue
            name = row.get("name") or ""
            if not name:
                continue
            tags = {"shop": kind} if category == "shop" else {"landuse": kind} if category == "landuse" else {}
            found.append({"name": name, "lat": float(row["lat"]), "lon": float(row["lon"]), "tags": tags})
    if failures == len(NOMINATIM_QUERIES):
        raise NurseryServiceError("Address search service is not reachable.")
    return found


def _overpass_nurseries(lat: float, lon: float, radius_km: int, deadline: float) -> list[dict]:
    around = f"(around:{radius_km * 1000},{lat},{lon})"
    query = f"""[out:json][timeout:20];
(
  nwr["landuse"="plant_nursery"]{around};
  nwr["shop"="garden_centre"]{around};
  nwr["shop"="plants"]{around};
  nw["name"~"{NAME_PATTERN}",i]{around};
);
out center tags 200;"""
    found = []
    for el in _overpass(query, deadline):
        tags = el.get("tags", {})
        if tags.get("amenity") == "kindergarten":
            continue
        name = tags.get("name") or tags.get("name:en") or tags.get("name:bn")
        plat = el.get("lat") or el.get("center", {}).get("lat")
        plon = el.get("lon") or el.get("center", {}).get("lon")
        if name and plat is not None and plon is not None:
            found.append({"name": name, "lat": plat, "lon": plon, "tags": tags})
    return found


def nurseries_near(lat: float, lon: float, radius_km: int, deadline: float | None = None) -> list[dict]:
    """
    Named nurseries within radius_km, nearest first.

    Uses two OpenStreetMap services and merges them: Nominatim (reliable) and
    Overpass (finds more, but is often busy). If one fails, the other is used.
    """
    deadline = deadline or time.monotonic() + 60
    key = f"nurseries-v2:{lat:.3f}:{lon:.3f}:{radius_km}"
    if (hit := cache.get(key)) is not None:
        return hit

    # Ask both services at the same time; use whatever comes back.
    raw, errors_seen = [], 0
    source_deadline = min(deadline, time.monotonic() + 25)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(src, lat, lon, radius_km, source_deadline) for src in (_nominatim_nurseries, _overpass_nurseries)]
        for future in futures:
            try:
                raw += future.result()
            except NurseryServiceError:
                errors_seen += 1
    if errors_seen == 2:
        raise NurseryServiceError("The nursery map service is busy right now. Please try again in a minute.")

    results, seen = [], set()
    for item in raw:
        km = _distance_km(lat, lon, item["lat"], item["lon"])
        if km > radius_km:
            continue
        dedupe = (item["name"].strip().lower(), round(item["lat"], 3), round(item["lon"], 3))
        if dedupe in seen:
            continue
        seen.add(dedupe)
        results.append({"name": item["name"], "lat": item["lat"], "lon": item["lon"], "km": round(km, 1), "kind": _kind(item["tags"])})

    results.sort(key=lambda n: n["km"])
    cache.set(key, results, CACHE_SECONDS)
    return results


def search(*, radius_km: int, address: str = "", lat: float | None = None, lon: float | None = None) -> dict:
    """Find named nurseries within exactly radius_km of an address or a point (nearest first)."""
    if radius_km not in RADII_KM:
        raise ValueError("Unsupported radius")
    if lat is None or lon is None:
        place = geocode(address)
    else:
        place = {"lat": lat, "lon": lon, "label": "your location"}
    nurseries = nurseries_near(place["lat"], place["lon"], radius_km, time.monotonic() + 60)
    return {"center": place, "radius_km": radius_km, "nurseries": nurseries}
