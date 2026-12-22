import re
from math import asin, cos, radians, sin, sqrt

CITIES = {
    "Dallas, TX": (32.78, -96.80), "Tyler, TX": (32.35, -95.30), "Shreveport, LA": (32.52, -93.75),
    "Monroe, LA": (32.51, -92.12), "Jackson, MS": (32.30, -90.18), "Meridian, MS": (32.36, -88.70),
    "Birmingham, AL": (33.52, -86.80), "Atlanta, GA": (33.75, -84.39), "Chicago, IL": (41.88, -87.63),
    "Gary, IN": (41.59, -87.35), "Fort Wayne, IN": (41.08, -85.14), "Lima, OH": (40.74, -84.11),
    "Columbus, OH": (39.96, -83.00), "Los Angeles, CA": (34.05, -118.24), "Barstow, CA": (34.90, -117.02),
    "Las Vegas, NV": (36.17, -115.14), "St. George, UT": (37.10, -113.58), "Grand Junction, CO": (39.06, -108.55),
    "Denver, CO": (39.74, -104.99), "Memphis, TN": (35.15, -90.05), "Nashville, TN": (36.16, -86.78),
    "Knoxville, TN": (35.96, -83.92), "Asheville, NC": (35.60, -82.55), "Charlotte, NC": (35.23, -80.84),
    "Phoenix, AZ": (33.45, -112.07), "Miami, FL": (25.76, -80.19),
}


def miles(a: str, b: str) -> float:
    (la1, lo1), (la2, lo2) = (tuple(map(radians, CITIES[c])) for c in (a, b))
    h = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 2 * 3959 * asin(sqrt(h))


def find_city(text: str, destination: str = "") -> str:
    """The last city named in the text; the destination counts only when it is the only one."""
    found = [(m.start(), city) for city in CITIES
             for m in re.finditer(rf"\b{re.escape(city.split(',')[0])}(?!\w)", text, re.IGNORECASE)]
    elsewhere = [f for f in found if f[1] != destination]
    return max(elsewhere or found)[1] if found else ""
