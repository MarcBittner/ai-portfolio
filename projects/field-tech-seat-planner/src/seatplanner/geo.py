from functools import lru_cache
from math import asin, cos, radians, sin, sqrt

from .model import Office

ROAD_FACTOR = 1.17
MPH = 60

CITIES = {
    "albany": (42.65, -73.75), "albuquerque": (35.08, -106.65), "anchorage": (61.22, -149.90),
    "atlanta": (33.75, -84.39), "austin": (30.27, -97.74), "baltimore": (39.29, -76.61),
    "baton rouge": (30.45, -91.19), "billings": (45.78, -108.50), "birmingham": (33.52, -86.80),
    "boise": (43.62, -116.20), "boston": (42.36, -71.06), "buffalo": (42.89, -78.88),
    "charleston": (32.78, -79.93), "charlotte": (35.23, -80.84), "chattanooga": (35.05, -85.31),
    "chicago": (41.88, -87.63), "cincinnati": (39.10, -84.51), "cleveland": (41.50, -81.69),
    "colorado springs": (38.83, -104.82), "columbia": (34.00, -81.03), "columbus": (39.96, -83.00),
    "dallas": (32.78, -96.80), "dayton": (39.76, -84.19), "denver": (39.74, -104.99),
    "des moines": (41.59, -93.62), "detroit": (42.33, -83.05), "el paso": (31.76, -106.49),
    "fort wayne": (41.08, -85.14), "fort worth": (32.76, -97.33), "fresno": (36.74, -119.79),
    "grand rapids": (42.96, -85.67), "greenville": (34.85, -82.40), "hartford": (41.76, -72.69),
    "honolulu": (21.31, -157.86), "houston": (29.76, -95.37), "huntsville": (34.73, -86.59),
    "indianapolis": (39.77, -86.16), "jackson": (32.30, -90.18), "jacksonville": (30.33, -81.66),
    "kansas city": (39.10, -94.58), "knoxville": (35.96, -83.92), "las vegas": (36.17, -115.14),
    "lexington": (38.04, -84.50), "lincoln": (40.81, -96.70), "little rock": (34.75, -92.29),
    "los angeles": (34.05, -118.24), "louisville": (38.25, -85.76), "madison": (43.07, -89.40),
    "memphis": (35.15, -90.05), "miami": (25.76, -80.19), "milwaukee": (43.04, -87.91),
    "minneapolis": (44.98, -93.27), "mobile": (30.69, -88.04), "nashville": (36.16, -86.78),
    "new orleans": (29.95, -90.07), "new york": (40.71, -74.01), "norfolk": (36.85, -76.29),
    "oklahoma city": (35.47, -97.52), "omaha": (41.26, -95.93), "orlando": (28.54, -81.38),
    "philadelphia": (39.95, -75.17), "phoenix": (33.45, -112.07), "pittsburgh": (40.44, -80.00),
    "portland": (45.52, -122.68), "providence": (41.82, -71.41), "raleigh": (35.78, -78.64),
    "reno": (39.53, -119.81), "richmond": (37.54, -77.44), "rochester": (43.16, -77.61),
    "sacramento": (38.58, -121.49), "salt lake city": (40.76, -111.89), "san antonio": (29.42, -98.49),
    "san diego": (32.72, -117.16), "san francisco": (37.77, -122.42), "san jose": (37.34, -121.89),
    "savannah": (32.08, -81.09), "seattle": (47.61, -122.33), "sioux falls": (43.55, -96.73),
    "spokane": (47.66, -117.43), "springfield": (37.21, -93.29), "st. louis": (38.63, -90.20),
    "syracuse": (43.05, -76.15), "tampa": (27.95, -82.46), "toledo": (41.65, -83.54),
    "tucson": (32.22, -110.97), "tulsa": (36.15, -95.99), "washington": (38.91, -77.04),
    "wichita": (37.69, -97.34),
}


@lru_cache(maxsize=4096)
def _miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    a1, o1, a2, o2 = map(radians, (lat1, lon1, lat2, lon2))
    h = sin((a2 - a1) / 2) ** 2 + cos(a1) * cos(a2) * sin((o2 - o1) / 2) ** 2
    return 2 * 3959 * asin(sqrt(min(1.0, h))) * ROAD_FACTOR


def miles(a: Office, b: Office) -> float:
    """Road miles one way, estimated from the straight line."""
    return _miles(a.lat, a.lon, b.lat, b.lon)
