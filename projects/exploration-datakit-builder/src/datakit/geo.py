"""UTM (WGS84) to longitude and latitude, southern hemisphere. Series from Snyder, USGS PP 1395, p. 63."""
import math

A = 6378137.0
E2 = 0.00669437999014
EP2 = E2 / (1 - E2)
K0 = 0.9996
ZONE = 35


def to_lonlat(easting: float, northing: float, zone: int = ZONE) -> tuple[float, float]:
    x = easting - 500_000.0
    mu = (northing - 10_000_000.0) / K0 / (A * (1 - E2 / 4 - 3 * E2**2 / 64 - 5 * E2**3 / 256))
    e1 = (1 - math.sqrt(1 - E2)) / (1 + math.sqrt(1 - E2))
    p = (mu + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu) + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
         + (151 * e1**3 / 96) * math.sin(6 * mu))
    s, c, t = math.sin(p), math.cos(p), math.tan(p)
    n = A / math.sqrt(1 - E2 * s * s)
    r = A * (1 - E2) / (1 - E2 * s * s) ** 1.5
    t2, cc, d = t * t, EP2 * c * c, x / (n * K0)
    lat = p - (n * t / r) * (d**2 / 2 - (5 + 3 * t2 + 10 * cc - 4 * cc**2 - 9 * EP2) * d**4 / 24
                             + (61 + 90 * t2 + 298 * cc + 45 * t2**2 - 252 * EP2 - 3 * cc**2) * d**6 / 720)
    lon = (d - (1 + 2 * t2 + cc) * d**3 / 6 + (5 - 2 * cc + 28 * t2 - 3 * cc**2 + 8 * EP2 + 24 * t2**2) * d**5 / 120) / c
    return round(zone * 6 - 183 + math.degrees(lon), 6), round(math.degrees(lat), 6)
