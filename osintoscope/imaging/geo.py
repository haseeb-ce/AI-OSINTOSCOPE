"""Offline location helpers: nearest known city for GPS, and city names found in text.
Tiny built-in gazetteer of big public cities (no downloads). Good enough for a demo, not for navigation."""
from __future__ import annotations

import math
import re

CITIES = [  # (name, country, lat, lon)
    ("Rotterdam", "NL", 51.9225, 4.4792), ("Utrecht", "NL", 52.0907, 5.1214), ("Amsterdam", "NL", 52.3676, 4.9041),
    ("Lisbon", "PT", 38.7223, -9.1393), ("Porto", "PT", 41.1579, -8.6291), ("Madrid", "ES", 40.4168, -3.7038),
    ("Barcelona", "ES", 41.3874, 2.1686), ("Paris", "FR", 48.8566, 2.3522), ("London", "GB", 51.5072, -0.1276),
    ("Berlin", "DE", 52.52, 13.405), ("Munich", "DE", 48.1351, 11.582), ("Rome", "IT", 41.9028, 12.4964),
    ("Vienna", "AT", 48.2082, 16.3738), ("Stockholm", "SE", 59.3293, 18.0686), ("Moscow", "RU", 55.7558, 37.6173),
    ("Istanbul", "TR", 41.0082, 28.9784), ("Cairo", "EG", 30.0444, 31.2357), ("Lagos", "NG", 6.5244, 3.3792),
    ("Nairobi", "KE", -1.2921, 36.8219), ("Johannesburg", "ZA", -26.2041, 28.0473), ("Dubai", "AE", 25.2048, 55.2708),
    ("Islamabad", "PK", 33.6844, 73.0479), ("Lahore", "PK", 31.5204, 74.3587), ("Karachi", "PK", 24.8607, 67.0011),
    ("Delhi", "IN", 28.6139, 77.209), ("Mumbai", "IN", 19.076, 72.8777), ("Bangkok", "TH", 13.7563, 100.5018),
    ("Singapore", "SG", 1.3521, 103.8198), ("Jakarta", "ID", -6.2088, 106.8456), ("Beijing", "CN", 39.9042, 116.4074),
    ("Seoul", "KR", 37.5665, 126.978), ("Tokyo", "JP", 35.6762, 139.6503), ("Sydney", "AU", -33.8688, 151.2093),
    ("Toronto", "CA", 43.6532, -79.3832), ("New York", "US", 40.7128, -74.006), ("Chicago", "US", 41.8781, -87.6298),
    ("Los Angeles", "US", 34.0522, -118.2437), ("San Francisco", "US", 37.7749, -122.4194),
    ("Mexico City", "MX", 19.4326, -99.1332), ("Sao Paulo", "BR", -23.5505, -46.6333), ("Buenos Aires", "AR", -34.6037, -58.3816),
]


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl, dp = math.radians(lon2 - lon1), p2 - p1
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0088 * 2 * math.asin(math.sqrt(a))


def nearest_places(lat: float, lon: float, k: int = 3) -> list[dict]:
    rows = sorted(({"name": n, "country": c, "lat": la, "lon": lo, "distance_km": round(haversine_km(lat, lon, la, lo), 1)}
                   for n, c, la, lo in CITIES), key=lambda r: r["distance_km"])
    return rows[:k]


def find_places_in_text(text: str) -> list[dict]:
    """City names mentioned in text (word-boundary, case-insensitive). 'Sao Paulo' also matches 'São Paulo'."""
    t = text.replace("ã", "a").replace("Ã", "A")
    found = []
    for n, c, la, lo in CITIES:
        hits = len(re.findall(r"\b" + re.escape(n) + r"\b", t, flags=re.IGNORECASE))
        if hits:
            found.append({"name": n, "country": c, "lat": la, "lon": lo, "mentions": hits})
    return found


def location_candidates(exif: dict | None = None, text: str = "") -> list[dict]:
    """Ranked location guesses. EXIF GPS is strong evidence (0.95); a city name in the text is weak (0.4+)."""
    out = []
    gps = (exif or {}).get("gps")
    if gps:
        near = nearest_places(gps["lat"], gps["lon"], 1)[0]
        close = near["distance_km"] <= 60
        out.append({"label": f"{near['name']}, {near['country']}" if close else f"{gps['lat']}, {gps['lon']}",
                    "lat": gps["lat"], "lon": gps["lon"], "source": "exif_gps", "confidence": 0.95,
                    "detail": f"GPS in photo metadata; nearest known city {near['name']} ({near['distance_km']} km)."})
    for p in find_places_in_text(text):
        out.append({"label": f"{p['name']}, {p['country']}", "lat": p["lat"], "lon": p["lon"], "source": "text",
                    "confidence": round(min(0.4 + 0.1 * (p["mentions"] - 1), 0.6), 2),
                    "detail": f"City name appears {p['mentions']}x in text found in the image."})
    return sorted(out, key=lambda c: -c["confidence"])
