"""The editable model: a plate with through holes, exported as a mesh or as parametric code."""

import math

import numpy as np
from pydantic import BaseModel, Field, model_validator

SEGMENTS = 40


class Feature(BaseModel):
    x: float
    y: float
    diameter: float = Field(gt=0.5, le=500)


class Part(BaseModel):
    width: float = Field(gt=5, le=2000)
    height: float = Field(gt=5, le=2000)
    thickness: float = Field(gt=0.2, le=300)
    holes: list[Feature] = Field(default_factory=list, max_length=60)

    @model_validator(mode="after")
    def buildable(self):
        for i, h in enumerate(self.holes, 1):
            r = h.diameter / 2
            if not (r < h.x < self.width - r and r < h.y < self.height - r):
                raise ValueError(f"Hole {i} crosses the edge of the plate. Move it or make it smaller.")
            for j, o in enumerate(self.holes[: i - 1], 1):
                if math.hypot(h.x - o.x, h.y - o.y) <= r + o.diameter / 2:
                    raise ValueError(f"Holes {j} and {i} overlap.")
        return self


def warnings(part: Part) -> list[str]:
    """Shop rule of thumb: leave at least one plate thickness of metal around a hole."""
    out = []
    for i, h in enumerate(part.holes, 1):
        wall = min(h.x, part.width - h.x, h.y, part.height - h.y) - h.diameter / 2
        if wall < part.thickness:
            out.append(f"Hole {i}: {wall:.1f} mm to the edge, less than the {part.thickness:g} mm thickness.")
    return out


def volume(part: Part) -> float:
    holes = sum(SEGMENTS / 2 * (h.diameter / 2) ** 2 * math.sin(2 * math.pi / SEGMENTS) for h in part.holes)
    return (part.width * part.height - holes) * part.thickness


def _loops(part: Part) -> list[np.ndarray]:
    loops = [np.array([(0, 0), (part.width, 0), (part.width, part.height), (0, part.height)], float)]
    angle = np.linspace(0, 2 * np.pi, SEGMENTS, endpoint=False)
    for h in part.holes:
        r = h.diameter / 2
        loops.append(np.column_stack([h.x + r * np.cos(angle), h.y + r * np.sin(angle)]))
    return [np.round(loop, 5) for loop in loops]


def cap_triangles(part: Part) -> list[tuple]:
    """Triangulate the face with holes by cutting it into vertical strips."""
    edges = [(tuple(a), tuple(b)) for loop in _loops(part) for a, b in zip(loop, np.roll(loop, -1, 0), strict=True)]
    xs = sorted({p[0] for e in edges for p in e})

    def y_at(edge, x):
        (ax, ay), (bx, by) = edge
        if x == ax:
            return ay
        if x == bx:
            return by
        return round(ay + (by - ay) * (x - ax) / (bx - ax), 5)

    strips = []
    points: dict[float, set] = {x: set() for x in xs}
    for left, right in zip(xs, xs[1:], strict=False):
        mid = (left + right) / 2
        span = [e for e in edges if min(e[0][0], e[1][0]) < mid < max(e[0][0], e[1][0])]
        span.sort(key=lambda e: y_at(e, mid))
        pairs = list(zip(span[::2], span[1::2], strict=True))
        strips.append((left, right, pairs))
        for low, high in pairs:
            for x in (left, right):
                points[x].update((y_at(low, x), y_at(high, x)))

    triangles = []
    for left, right, pairs in strips:
        for low, high in pairs:
            sides = []
            for x in (left, right):
                lo, hi = y_at(low, x), y_at(high, x)
                sides.append([(x, y) for y in sorted(points[x]) if lo <= y <= hi])
            a, b = sides
            i = j = 0
            while i < len(a) - 1 or j < len(b) - 1:
                if j < len(b) - 1 and (i == len(a) - 1 or b[j + 1][1] <= a[i + 1][1]):
                    triangles.append((a[i], b[j], b[j + 1]))
                    j += 1
                else:
                    triangles.append((a[i], b[j], a[i + 1]))
                    i += 1
    return triangles


def mesh(part: Part) -> list[tuple]:
    caps = cap_triangles(part)
    t = part.thickness
    out = []
    used: dict[tuple, int] = {}
    for a, b, c in caps:
        out.append(((*a, t), (*b, t), (*c, t)))
        out.append(((*a, 0.0), (*c, 0.0), (*b, 0.0)))
        for p, q in ((a, b), (b, c), (c, a)):
            used[(p, q)] = used.get((p, q), 0) + 1
    for p, q in [e for e in used if (e[1], e[0]) not in used]:
        out.append(((*p, 0.0), (*q, 0.0), (*q, t)))
        out.append(((*p, 0.0), (*q, t), (*p, t)))
    return out


def to_stl(part: Part) -> str:
    lines = ["solid part"]
    for tri in mesh(part):
        a, b, c = (np.array(v, float) for v in tri)
        n = np.cross(b - a, c - a)
        n = n / (np.linalg.norm(n) or 1)
        lines.append(f"facet normal {n[0]:.5f} {n[1]:.5f} {n[2]:.5f}\n outer loop")
        lines += [f"  vertex {v[0]:.5f} {v[1]:.5f} {v[2]:.5f}" for v in (a, b, c)]
        lines.append(" endloop\nendfacet")
    lines.append("endsolid part")
    return "\n".join(lines) + "\n"


def to_openscad(part: Part) -> str:
    rows = "".join(f"  [{h.x:.2f}, {h.y:.2f}, {h.diameter:.2f}],\n" for h in part.holes)
    return (
        "// Editable model. All sizes in mm.\n"
        f"width = {part.width:g};\nheight = {part.height:g};\nthickness = {part.thickness:g};\n"
        f"holes = [  // [x, y, diameter]\n{rows}];\n\n"
        "difference() {\n  cube([width, height, thickness]);\n"
        "  for (h = holes) translate([h[0], h[1], -1])\n"
        "    cylinder(d = h[2], h = thickness + 2, $fn = 64);\n}\n"
    )
