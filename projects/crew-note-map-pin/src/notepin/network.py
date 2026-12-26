"""The map of roads, streams and assets, read from GeoJSON and refused with a reason when it cannot be right."""

import re
from functools import lru_cache
from pathlib import Path

import numpy as np

from .geo import OnLine, Plane

MAX_POINTS, MAX_LINES, MAX_VERTICES, MAX_KM = 400, 200, 6000, 40
ON_ROAD = 30.0
NAME = re.compile(r"[^\x00-\x1f<>]{1,60}")
SAMPLE = Path(__file__).parent / "data" / "network.json"


class BadNetwork(ValueError):
    """The message is shown to the reader."""


def _text(props: dict, key: str, n: int) -> str:
    value = props.get(key)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = str(value)
    if not isinstance(value, str) or not NAME.fullmatch(value.strip()):
        raise BadNetwork(f'Feature {n} needs a property "{key}" of 1 to 60 characters.')
    return value.strip()


def _pairs(coords, n: int, least: int) -> list[tuple[float, float]]:
    out = []
    if not isinstance(coords, list) or len(coords) < least:
        raise BadNetwork(f"Feature {n} has no usable coordinates.")
    for c in coords:
        if not isinstance(c, list) or len(c) < 2 or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in c[:2]):
            raise BadNetwork(f"Feature {n} has a coordinate that is not a pair of numbers.")
        lon, lat = float(c[0]), float(c[1])
        if not (abs(lon) <= 1e9 and abs(lat) <= 1e9):
            raise BadNetwork(f"Feature {n} has a coordinate that is not a usable number.")
        if abs(lon) > 180 or abs(lat) > 90:
            if abs(lon) <= 90 and abs(lat) <= 180:
                raise BadNetwork(f"Feature {n} has latitude first. GeoJSON wants longitude, then latitude.")
            raise BadNetwork(f"Feature {n} has {lon:g}, {lat:g}. That looks like metres or feet. "
                             "Export the file as longitude and latitude (EPSG:4326).")
        out.append((lon, lat))
    return out


class Network:
    def __init__(self, geojson: dict):
        features = geojson.get("features") if isinstance(geojson, dict) else None
        if not isinstance(features, list) or not features:
            raise BadNetwork("This is not a GeoJSON FeatureCollection with features in it.")
        if len(features) > MAX_POINTS + MAX_LINES:
            raise BadNetwork(f"At most {MAX_POINTS} assets and {MAX_LINES} lines fit in this demo.")
        self.ids: list[str] = []
        self.names: list[str] = []
        self.kinds: list[str] = []
        points, lines = [], []
        for n, f in enumerate(features, 1):
            if not isinstance(f, dict) or not isinstance(f.get("geometry"), dict):
                raise BadNetwork(f"Feature {n} has no geometry.")
            props = f["properties"] if isinstance(f.get("properties"), dict) else {}
            shape, coords = f["geometry"].get("type"), f["geometry"].get("coordinates")
            if shape == "Point":
                points += _pairs([coords], n, 1)
                self.ids.append(_text(props, "id", n))
                self.kinds.append(_text(props, "kind", n).lower())
                self.names.append(_text(props, "name", n) if props.get("name") else self.ids[-1])
            elif shape == "LineString":
                kind = _text(props, "kind", n).lower()
                if kind not in ("road", "water"):
                    raise BadNetwork(f'Feature {n} is a line, so its "kind" must be "road" or "water".')
                pairs = _pairs(coords, n, 2)
                pairs = [p for i, p in enumerate(pairs) if i == 0 or p != pairs[i - 1]]
                if len(pairs) < 2:
                    raise BadNetwork(f"Feature {n} is a line with no length.")
                lines.append((_text(props, "name", n), kind, pairs))
            else:
                raise BadNetwork(f"Feature {n} is a {str(shape)[:30]}. Only Point and LineString are read.")
        if not points:
            raise BadNetwork("There is no asset (Point) in this file.")
        if len(points) > MAX_POINTS or len(lines) > MAX_LINES or sum(len(p) for _, _, p in lines) > MAX_VERTICES:
            raise BadNetwork(f"At most {MAX_POINTS} assets, {MAX_LINES} lines and {MAX_VERTICES} line points fit in this demo.")
        if len({i.lower() for i in self.ids}) != len(self.ids):
            twice = next(i for i in self.ids if [x.lower() for x in self.ids].count(i.lower()) > 1)
            raise BadNetwork(f"Two assets have the id {twice}.")
        if len({name.lower() for name, _, _ in lines}) != len(lines):
            raise BadNetwork("Two lines have the same name. Join them into one line, or name them apart.")
        everything = np.array(points + [p for _, _, ps in lines for p in ps])
        low, high = everything.min(0), everything.max(0)
        self.plane = Plane(*((low + high) / 2))
        self.low, self.high = self.plane.to_xy([low, high])
        if (self.high - self.low).max() > MAX_KM * 1000:
            raise BadNetwork(f"The file covers more than {MAX_KM} km. Cut it to one crew's area.")
        self.xy = self.plane.to_xy(points)
        self.lonlat = points
        self.lines = {name: self.plane.to_xy(ps) for name, _, ps in lines}
        self.roads = [name for name, kind, _ in lines if kind == "road"]
        self.waters = [name for name, kind, _ in lines if kind == "water"]
        self.river = max(self.waters, key=self._length, default=None)
        self._assets_on: dict[str, OnLine] = {}
        self.road_of = self._roads()

    def _length(self, name: str) -> float:
        d = np.diff(self.lines[name], axis=0)
        return float(np.hypot(d[:, 0], d[:, 1]).sum())

    def _roads(self) -> list[str | None]:
        if not self.roads:
            return [None] * len(self.ids)
        gaps = np.array([OnLine(self.xy, self.lines[r]).distance for r in self.roads])
        return [self.roads[k] if gaps[k, i] <= ON_ROAD else None for i, k in enumerate(gaps.argmin(0))]

    def on(self, name: str, pts: np.ndarray) -> OnLine:
        """Where points fall on a line. The assets do not move, so theirs is worked out once."""
        if pts is not self.xy:
            return OnLine(pts, self.lines[name])
        if name not in self._assets_on:
            self._assets_on[name] = OnLine(pts, self.lines[name])
        return self._assets_on[name]

    def index(self, asset_id: str) -> int:
        return self.ids.index(asset_id)



@lru_cache(1)
def sample() -> Network:
    import json

    return Network(json.loads(SAMPLE.read_text()))
