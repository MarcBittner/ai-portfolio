"""Plane geometry in metres, for one network a few tens of kilometres wide at most."""

import math

import numpy as np

A = 6378137.0
E2 = 0.00669437999014
PIECE = 60_000


class Plane:
    """Metres east and north of a WGS 84 origin, using the ellipsoid's two radii at that latitude."""

    def __init__(self, lon0: float, lat0: float):
        self.lon0, self.lat0 = lon0, lat0
        w = 1 - E2 * math.sin(math.radians(lat0)) ** 2
        self.north = math.radians(1) * A * (1 - E2) / w**1.5
        self.east = math.radians(1) * A / math.sqrt(w) * math.cos(math.radians(lat0))

    def to_xy(self, lonlat) -> np.ndarray:
        p = np.asarray(lonlat, float).reshape(-1, 2)
        return np.column_stack(((p[:, 0] - self.lon0) * self.east, (p[:, 1] - self.lat0) * self.north))

    def to_lonlat(self, xy) -> np.ndarray:
        p = np.asarray(xy, float).reshape(-1, 2)
        return np.column_stack((p[:, 0] / self.east + self.lon0, p[:, 1] / self.north + self.lat0))


class OnLine:
    """Where each point falls on a line: nearest spot, distance, distance along the line, and which side."""

    def __init__(self, points: np.ndarray, line: np.ndarray):
        # In small pieces, because points times segments would not fit the container for a whole grid.
        step = max(1, PIECE // (len(line) - 1))
        if len(points) <= step:
            self._run(points, line)
            return
        parts = [OnLine(points[i : i + step], line) for i in range(0, len(points), step)]
        for name in ("spot", "distance", "along", "left"):
            setattr(self, name, np.concatenate([getattr(p, name) for p in parts]))

    def _run(self, points: np.ndarray, line: np.ndarray) -> None:
        a, b = line[:-1], line[1:]
        d = b - a
        length = np.hypot(d[:, 0], d[:, 1])
        start = np.concatenate(([0.0], np.cumsum(length)[:-1]))
        rel = points[:, None, :] - a[None, :, :]
        t = np.clip((rel * d).sum(2) / length**2, 0, 1)
        spots = a + t[..., None] * d
        gap = np.hypot(*np.moveaxis(points[:, None, :] - spots, 2, 0))
        k = gap.argmin(1)
        rows = np.arange(len(points))
        self.spot = spots[rows, k]
        self.distance = gap[rows, k]
        self.along = start[k] + t[rows, k] * length[k]
        self.left = self._left(points, line, k, t[rows, k], d, length)

    def _left(self, points, line, k, t, d, length) -> np.ndarray:
        """Positive on the left of the direction of travel. At a bend the two segments' directions are averaged,
        because either one alone can put a point on the wrong side of the corner."""
        unit = d / length[:, None]
        way = unit[k].copy()
        before = (t <= 0) & (k > 0)
        after = (t >= 1) & (k < len(unit) - 1)
        way[before] += unit[k[before] - 1]
        way[after] += unit[k[after] + 1]
        off = points - self.spot
        cross = way[:, 0] * off[:, 1] - way[:, 1] * off[:, 0]
        return np.where(cross >= 0, 1.0, -1.0) * self.distance


COMPASS = {
    "north": 0, "northeast": 45, "east": 90, "southeast": 135,
    "south": 180, "southwest": 225, "west": 270, "northwest": 315,
}


def cone(offset: np.ndarray, bearing: float, half: float) -> np.ndarray:
    """Metres inside (positive) or outside the cone `half` degrees either side of a compass bearing."""
    r = np.hypot(offset[:, 0], offset[:, 1])
    angle = np.degrees(np.arctan2(offset[:, 0], offset[:, 1]))
    off = np.abs((angle - bearing + 180) % 360 - 180)
    return r * np.sin(np.radians(np.clip(half - off, -90, 90)))


def word_for(offset) -> str:
    """The nearest of the eight compass words for an east, north offset."""
    angle = math.degrees(math.atan2(offset[0], offset[1])) % 360
    return min(COMPASS, key=lambda w: abs((COMPASS[w] - angle + 180) % 360 - 180))
