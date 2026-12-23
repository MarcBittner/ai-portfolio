"""Invented farms and forest-loss detections. None of it describes a real person or place of work."""

import csv
import io
import math

from .ingest import COLUMNS

LAT, LON = 4.80, -75.70  # hill country used for the invented sample


def _f(v, places=6):
    return f"{v:.{places}f}"


def square(lat, lon, ha, places=6, close=True):
    half = math.sqrt(ha * 10000) / 2
    dy, dx = half / 110574, half / (111320 * math.cos(math.radians(lat)))
    pts = [(lat - dy, lon - dx), (lat - dy, lon + dx), (lat + dy, lon + dx), (lat + dy, lon - dx)]
    if close:
        pts.append(pts[0])
    return "; ".join(f"{_f(a, places)} {_f(b, places)}" for a, b in pts)


def at(i):
    return LAT + (i // 4) * 0.012 + 0.000137, LON + (i % 4) * 0.012 + 0.000219


def sample_csv():
    rows = []

    def add(ref, area, lat="", lon="", polygon="", country="CO"):
        rows.append(dict(zip(COLUMNS, (ref, country, area, lat, lon, polygon))))

    def point(i, ref, area, places=6):
        la, lo = at(i)
        add(ref, area, _f(la, places), _f(lo, places))

    point(0, "F-001", "1.8")
    add("F-002", "5.2", polygon=square(*at(1), 5.2))
    point(2, "F-003", "2.4")                                   # forest loss after the cut-off
    add("F-004", "6.0", polygon=square(*at(3), 6.0))           # forest loss after the cut-off
    point(4, "F-005", "1.1", places=3)                         # too few decimals
    point(5, "F-006", "7.5")                                   # large plot given as a point
    la, lo = at(6)
    add("F-007", "1.6", _f(lo), _f(la))                        # swapped columns
    la, lo = at(7)
    add("F-008", "2,0", _f(la).replace(".", ","), _f(lo).replace(".", ","))
    add("F-009", "4.5", polygon=square(*at(8), 4.5, close=False))
    la, lo = at(9)
    add("F-010", "3.0", polygon=square(la, lo, 3.0))
    add("F-011", "3.0", polygon=square(la, lo + 0.0012, 3.0))  # overlaps F-010 by a small slice
    la, lo = at(10)
    bow = [(la, lo), (la + 0.002, lo + 0.002), (la, lo + 0.002), (la + 0.002, lo), (la, lo)]
    add("F-012", "2.0", polygon="; ".join(f"{_f(a)} {_f(b)}" for a, b in bow))
    add("F-013", "8.0", polygon=square(*at(11), 5.0))           # declared area far from measured
    add("F-014", "1.2", "not recorded", "not recorded")
    point(12, "F-015", "1.5")                                   # loss before the cut-off only
    point(13, "F-016", "2.0")                                   # loss just outside the plot
    point(14, "F-017", "0.9")
    add("F-018", "3.3", polygon=square(*at(15), 3.55))
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def planted_detections():
    """(date, lat, lon, hectares) for the detections the sample list is built around."""
    out = []
    for i, day, north_m, ha in [(2, "2022-03-14", 40, 0.6), (3, "2023-08-02", 90, 1.1),
                                (12, "2019-05-21", 20, 0.5), (13, "2021-11-09", 105, 0.2)]:
        la, lo = at(i)
        out.append((day, la + north_m / 110574, lo, ha))
    return out
