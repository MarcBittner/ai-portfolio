"""Stem diameter from one stereo slice at breast height. Invented point data, real geometry."""
import math
import random
from itertools import pairwise

CONDITIONS = {
    "clear": {"label": "Clear daylight", "noise": 0.12, "arc": 150, "points": 70, "clutter": 0.00, "brush": 0},
    "dust": {"label": "Dust from the head", "noise": 0.30, "arc": 145, "points": 60, "clutter": 0.10, "brush": 0},
    "dusk": {"label": "Low sun and dusk", "noise": 0.25, "arc": 135, "points": 45, "clutter": 0.04, "brush": 0},
    "brush": {"label": "Brush in front of the stem", "noise": 0.15, "arc": 150, "points": 70, "clutter": 0.03,
              "brush": 18},
    "slope": {"label": "Steep slope, stem partly hidden", "noise": 0.18, "arc": 85, "points": 40, "clutter": 0.02,
              "brush": 0},
}

RELEASES = {
    "3.0": {"label": "3.0 (on machines now)", "note": "Fits one circle to every point in the slice.",
            "method": "plain", "trials": 0, "budget": None},
    "3.1": {"label": "3.1 candidate", "note": "Drops points that are not on the bark, and reports nothing when too "
            "little of the stem is seen.", "method": "robust", "trials": 36, "budget": None},
    "3.2": {"label": "3.2 candidate, light", "note": "Uses fewer points and trials to leave room on the machine "
            "computer. Always reports a diameter.", "method": "robust", "trials": 8, "budget": 16},
}

MIN_ARC_DEG = 62
TOLERANCE_IN = 0.35


def slice_points(seed: str, dbh: float, condition: str, drift: float = 0.0) -> list[tuple[float, float]]:
    """Points in inches, camera at the origin looking along +y. `drift` is a stereo calibration scale error."""
    c, rng = CONDITIONS[condition], random.Random(seed)
    r, cx, cy = dbh / 2, rng.uniform(-20, 20), rng.uniform(160, 300)
    facing = math.atan2(-cy, -cx)
    half = math.radians(c["arc"] * rng.uniform(0.85, 1.1)) / 2
    pts = []
    for _ in range(c["points"]):
        a = facing + rng.uniform(-half, half)
        d = r + rng.gauss(0, c["noise"])
        pts.append((cx + d * math.cos(a), cy + d * math.sin(a)))
    for _ in range(int(c["points"] * c["clutter"])):
        pts.append((cx + rng.uniform(-r, r) * 1.6, cy - r * rng.uniform(0.6, 1.9)))
    if c["brush"]:
        bx, by = cx + rng.choice((-1, 1)) * r * rng.uniform(0.5, 1.0), cy - r - rng.uniform(1.5, 4)
        pts += [(bx + rng.gauss(0, 1.1), by + rng.gauss(0, 0.8)) for _ in range(c["brush"])]
    return [(x * (1 + drift), y * (1 + drift)) for x, y in pts]


def _solve(m: list[list[float]], v: list[float]) -> list[float] | None:
    a = [row + [b] for row, b in zip(m, v)]
    for i in range(3):
        p = max(range(i, 3), key=lambda k: abs(a[k][i]))
        if abs(a[p][i]) < 1e-9:
            return None
        a[i], a[p] = a[p], a[i]
        for k in range(3):
            if k != i:
                f = a[k][i] / a[i][i]
                a[k] = [x - f * y for x, y in zip(a[k], a[i])]
    return [a[i][3] / a[i][i] for i in range(3)]


def fit_circle(pts: list[tuple[float, float]]) -> tuple[float, float, float] | None:
    """Algebraic (Kasa) least squares. Returns centre x, centre y, radius."""
    n = len(pts)
    if n < 3:
        return None
    mx, my = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    u = [(x - mx, y - my) for x, y in pts]
    m = [[0.0] * 3 for _ in range(3)]
    v = [0.0] * 3
    for x, y in u:
        row, z = (x, y, 1.0), x * x + y * y
        for i in range(3):
            v[i] += row[i] * z
            for j in range(3):
                m[i][j] += row[i] * row[j]
    s = _solve(m, v)
    if s is None:
        return None
    a, b, c = s
    rr = c + (a * a + b * b) / 4
    return (a / 2 + mx, b / 2 + my, math.sqrt(rr)) if rr > 0 else None


def _refine(pts, fit, steps: int = 8):
    """Geometric fit (Gauss-Newton); the algebraic fit reads small on a short arc."""
    cx, cy, r = fit
    for _ in range(steps):
        m = [[0.0] * 3 for _ in range(3)]
        v = [0.0] * 3
        for x, y in pts:
            d = math.hypot(x - cx, y - cy) or 1e-9
            row, e = (-(x - cx) / d, -(y - cy) / d, -1.0), d - r
            for i in range(3):
                v[i] -= row[i] * e
                for j in range(3):
                    m[i][j] += row[i] * row[j]
        s = _solve(m, v)
        if s is None or max(map(abs, s)) > 20:
            break
        cx, cy, r = cx + s[0], cy + s[1], r + s[2]
    return cx, cy, r


def _arc_deg(pts, cx, cy) -> float:
    angles = sorted(math.atan2(y - cy, x - cx) for x, y in pts)
    if len(angles) < 2:
        return 0.0
    gaps = [b - a for a, b in pairwise(angles)] + [angles[0] + 2 * math.pi - angles[-1]]
    return math.degrees(2 * math.pi - max(gaps))


def measure(pts: list[tuple[float, float]], release: str, seed: str = "") -> dict:
    spec = RELEASES[release]
    if spec["method"] == "plain":
        fit = fit_circle(pts)
        if fit is None:
            return {"dbh": None, "reason": "No fit"}
        return {"dbh": 2 * fit[2], "circle": fit, "used": list(range(len(pts)))}
    rng = random.Random(f"{seed}:{release}")
    idx = list(range(len(pts)))
    if spec["budget"] and len(idx) > spec["budget"]:
        idx = sorted(rng.sample(idx, spec["budget"]))
    best: list[int] = []
    for _ in range(spec["trials"]):
        fit = fit_circle([pts[i] for i in rng.sample(idx, min(5, len(idx)))])
        if fit is None or not 2 <= fit[2] <= 30 or fit[1] <= 0:
            continue
        cx, cy, r = fit
        near = [i for i in idx if abs(math.hypot(pts[i][0] - cx, pts[i][1] - cy) - r) < TOLERANCE_IN
                and (pts[i][0] - cx) * cx + (pts[i][1] - cy) * cy < 0]
        if len(near) > len(best):
            best = near
    chosen = best if len(best) >= 8 else idx
    fit = fit_circle([pts[i] for i in chosen])
    if fit is None:
        return {"dbh": None, "reason": "No fit"}
    fit = _refine([pts[i] for i in chosen], fit)
    if release == "3.1":
        arc = _arc_deg([pts[i] for i in chosen], fit[0], fit[1])
        if len(best) < 8 or arc < MIN_ARC_DEG:
            return {"dbh": None, "reason": f"Only {arc:.0f} degrees of bark seen", "circle": fit, "used": chosen}
    return {"dbh": 2 * fit[2], "circle": fit, "used": chosen}
