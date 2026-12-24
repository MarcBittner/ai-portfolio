import math
import re

CITIES = {
    "Bakersfield": (35.37, -119.02), "Bellingham": (48.75, -122.48), "Bend": (44.06, -121.31), "Boise": (43.62, -116.20),
    "Chico": (39.73, -121.84), "Eugene": (44.05, -123.09), "Everett": (47.98, -122.20), "Fresno": (36.74, -119.79),
    "Las Vegas": (36.17, -115.14), "Long Beach": (33.77, -118.19), "Los Angeles": (34.05, -118.24),
    "Medford": (42.33, -122.88), "Modesto": (37.64, -121.00), "Oakland": (37.80, -122.27), "Ontario": (34.06, -117.65),
    "Oxnard": (34.20, -119.18), "Phoenix": (33.45, -112.07), "Portland": (45.52, -122.68), "Redding": (40.59, -122.39),
    "Reno": (39.53, -119.81), "Riverside": (33.95, -117.40), "Sacramento": (38.58, -121.49), "Salem": (44.94, -123.04),
    "Salinas": (36.68, -121.66), "Salt Lake City": (40.76, -111.89), "San Diego": (32.72, -117.16),
    "San Francisco": (37.77, -122.42), "San Jose": (37.34, -121.89), "Santa Rosa": (38.44, -122.71),
    "Seattle": (47.61, -122.33), "Spokane": (47.66, -117.43), "Stockton": (37.96, -121.29), "Tacoma": (47.25, -122.44),
    "Tucson": (32.22, -110.97), "Vancouver WA": (45.64, -122.66), "Visalia": (36.33, -119.29), "Yakima": (46.60, -120.51),
}
_BY_LOWER = {k.lower(): v for k, v in CITIES.items()}


def locate(place: str) -> tuple[float, float] | None:
    """A city of the list, or 'latitude longitude' in degrees."""
    hit = _BY_LOWER.get(" ".join(place.split()).lower())
    if hit:
        return hit
    m = re.fullmatch(r"\s*(-?\d{1,2}(?:\.\d+)?)[ ;/]+(-?\d{1,3}(?:\.\d+)?)\s*", place)
    if m and abs(float(m[1])) <= 90 and abs(float(m[2])) <= 180:
        return float(m[1]), float(m[2])
    return None


def road_miles(a: str, b: str) -> float:
    """Straight-line miles plus 20%, a usual stand-in for road distance."""
    (la1, lo1), (la2, lo2) = locate(a), locate(b)
    p1, p2 = math.radians(la1), math.radians(la2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    return 1.2 * 3958.8 * 2 * math.asin(min(1.0, math.sqrt(h)))
