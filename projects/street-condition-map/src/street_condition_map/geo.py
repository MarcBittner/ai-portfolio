"""Local metric plane for a fictional city, hex binning and tile maths. Pure Python, no GIS libraries."""

import math

WIDTH_M = 4000.0
HEIGHT_M = 3000.0
ORIGIN = (32.4000, -86.5000)  # fictional city; south-west corner
M_PER_DEG_LAT = 111_320.0
M_PER_DEG_LON = 111_320.0 * math.cos(math.radians(ORIGIN[0]))
SIDE = 4000.0  # tile pyramid covers a square of this side, anchored at the origin
MAX_ZOOM = 3
HEX_ZOOMS = {0: 320.0, 1: 160.0, 2: 80.0}  # hex size (centre to corner, metres) per tile zoom


def to_latlon(x: float, y: float) -> tuple[float, float]:
    return ORIGIN[0] + y / M_PER_DEG_LAT, ORIGIN[1] + x / M_PER_DEG_LON


def dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def hex_cell(x: float, y: float, size: float) -> tuple[int, int]:
    """Axial coordinates of the pointy-top hexagon containing (x, y)."""
    q = (math.sqrt(3) / 3 * x - y / 3) / size
    r = (2 / 3 * y) / size
    return _round_axial(q, r)


def _round_axial(q: float, r: float) -> tuple[int, int]:
    s = -q - r
    rq, rr, rs = round(q), round(r), round(s)
    dq, dr, ds = abs(rq - q), abs(rr - r), abs(rs - s)
    if dq > dr and dq > ds:
        rq = -rr - rs
    elif dr > ds:
        rr = -rq - rs
    return int(rq), int(rr)


def hex_center(cell: tuple[int, int], size: float) -> tuple[float, float]:
    q, r = cell
    return size * math.sqrt(3) * (q + r / 2), size * 1.5 * r


def hex_corners(cell: tuple[int, int], size: float) -> list[tuple[float, float]]:
    cx, cy = hex_center(cell, size)
    return [(cx + size * math.cos(math.radians(60 * i - 30)), cy + size * math.sin(math.radians(60 * i - 30)))
            for i in range(6)]


def tile_bounds(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    n = 2**z
    w = SIDE / n
    return x * w, y * w, (x + 1) * w, (y + 1) * w


def valid_tile(z: int, x: int, y: int) -> bool:
    return 0 <= z <= MAX_ZOOM and 0 <= x < 2**z and 0 <= y < 2**z
