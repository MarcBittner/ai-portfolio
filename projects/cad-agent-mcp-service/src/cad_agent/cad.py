"""Small parametric part kernel: a stock shape plus through-holes, in millimetres.

Deterministic and dependency-free so the same code runs inside the job queue's
sandboxed child and in the server. Volumes are analytic; DFM rules follow
common 3-axis CNC practice.
"""

import math
from dataclasses import dataclass, field

MATERIALS = {  # density g/cm3, USD per kg stock, machinability factor
    "aluminum-6061": (2.70, 6.0, 1.0),
    "steel-1018": (7.87, 2.2, 2.4),
    "titanium-6al4v": (4.43, 70.0, 5.5),
    "abs": (1.04, 3.0, 0.5),
}
MAX_DIM = 1000.0
MAX_HOLES = 64
MIN_HOLE_DIA = 2.0
MIN_WALL = 1.5
MIN_THICKNESS = 1.0


class CadError(ValueError):
    pass


def _num(value, name, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise CadError(f"{name} must be a number")
    if not (lo < value <= hi) or math.isnan(value):
        raise CadError(f"{name} must be in ({lo}, {hi}]")
    return float(value)


@dataclass
class Hole:
    x: float
    y: float
    dia: float


@dataclass
class Part:
    name: str
    shape: str
    dims: dict
    material: str = "aluminum-6061"
    holes: list[Hole] = field(default_factory=list)

    @property
    def length(self) -> float:
        return self.dims["length"] if self.shape == "box" else 2 * self.dims["radius"]

    @property
    def width(self) -> float:
        return self.dims["width"] if self.shape == "box" else 2 * self.dims["radius"]

    @property
    def thickness(self) -> float:
        return self.dims["thickness"]

    def stock_volume(self) -> float:
        if self.shape == "box":
            return self.length * self.width * self.thickness
        return math.pi * self.dims["radius"] ** 2 * self.thickness

    def volume(self) -> float:
        return self.stock_volume() - sum(
            math.pi * (h.dia / 2) ** 2 * self.thickness for h in self.holes)

    def properties(self) -> dict:
        density, _, _ = MATERIALS[self.material]
        vol = self.volume()
        return {
            "name": self.name, "shape": self.shape, "material": self.material,
            "bbox_mm": [round(self.length, 3), round(self.width, 3), round(self.thickness, 3)],
            "holes": len(self.holes),
            "volume_mm3": round(vol, 2),
            "mass_g": round(vol / 1000 * density, 2),
        }

    def to_dict(self) -> dict:
        return {"name": self.name, "shape": self.shape, "dims": self.dims,
                "material": self.material,
                "holes": [{"x": h.x, "y": h.y, "dia": h.dia} for h in self.holes]}


def from_dict(d: dict) -> Part:
    part = box(**d["dims"], material=d["material"], name=d["name"]) if d["shape"] == "box" \
        else cylinder(**d["dims"], material=d["material"], name=d["name"])
    for h in d["holes"]:
        add_hole(part, h["x"], h["y"], h["dia"])
    return part


def box(length, width, thickness, material="aluminum-6061", name="part") -> Part:
    dims = {"length": _num(length, "length", 0, MAX_DIM), "width": _num(width, "width", 0, MAX_DIM),
            "thickness": _num(thickness, "thickness", 0, MAX_DIM)}
    return Part(str(name)[:40], "box", dims, _material(material))


def cylinder(radius, thickness, material="aluminum-6061", name="part") -> Part:
    dims = {"radius": _num(radius, "radius", 0, MAX_DIM / 2),
            "thickness": _num(thickness, "thickness", 0, MAX_DIM)}
    return Part(str(name)[:40], "cylinder", dims, _material(material))


def _material(material) -> str:
    if material not in MATERIALS:
        raise CadError(f"unknown material {material!r}; choose one of {sorted(MATERIALS)}")
    return material


def inside(part: Part, x: float, y: float, r: float) -> bool:
    if part.shape == "box":
        return r <= x <= part.length - r and r <= y <= part.width - r
    cx = cy = part.dims["radius"]
    return math.hypot(x - cx, y - cy) + r <= part.dims["radius"]


def add_hole(part: Part, x, y, dia) -> Part:
    if len(part.holes) >= MAX_HOLES:
        raise CadError(f"at most {MAX_HOLES} holes")
    x = _num(x, "x", 0, MAX_DIM)
    y = _num(y, "y", 0, MAX_DIM)
    dia = _num(dia, "dia", 0, MAX_DIM)
    if not inside(part, x, y, dia / 2):
        raise CadError("hole leaves the part outline")
    for other in part.holes:
        if math.hypot(other.x - x, other.y - y) < (other.dia + dia) / 2:
            raise CadError("hole overlaps an existing hole")
    part.holes.append(Hole(x, y, dia))
    return part


def dfm_check(part: Part) -> list[dict]:
    """Manufacturability findings; empty list means the part can be machined as drawn."""
    out = []
    if part.thickness < MIN_THICKNESS:
        out.append({"rule": "min-thickness", "detail": f"{part.thickness} mm < {MIN_THICKNESS} mm"})
    for i, h in enumerate(part.holes):
        if h.dia < MIN_HOLE_DIA:
            out.append({"rule": "min-hole-diameter", "hole": i,
                        "detail": f"{h.dia} mm < {MIN_HOLE_DIA} mm drill"})
        if h.dia > 0 and part.thickness / h.dia > 4:
            out.append({"rule": "hole-depth-ratio", "hole": i,
                        "detail": f"depth/diameter {part.thickness / h.dia:.1f} > 4"})
        edge = _edge_distance(part, h)
        if edge < MIN_WALL:
            out.append({"rule": "min-wall", "hole": i,
                        "detail": f"edge distance {edge:.2f} mm < {MIN_WALL} mm"})
    for i, a in enumerate(part.holes):
        for j in range(i + 1, len(part.holes)):
            b = part.holes[j]
            gap = math.hypot(a.x - b.x, a.y - b.y) - (a.dia + b.dia) / 2
            if gap < MIN_WALL:
                out.append({"rule": "min-web", "hole": i,
                            "detail": f"web to hole {j} is {gap:.2f} mm < {MIN_WALL} mm"})
    return out


def _edge_distance(part: Part, h: Hole) -> float:
    if part.shape == "box":
        return min(h.x, h.y, part.length - h.x, part.width - h.y) - h.dia / 2
    r = part.dims["radius"]
    return r - math.hypot(h.x - r, h.y - r) - h.dia / 2


def quote(part: Part, qty: int = 1) -> dict:
    density, price_kg, mach = MATERIALS[part.material]
    qty = int(_num(qty, "qty", 0, 10000))
    stock_kg = part.stock_volume() / 1e6 * density
    removed_cm3 = (part.stock_volume() - part.volume()) / 1000
    minutes = 6 + 4 * len(part.holes) * mach + removed_cm3 * 0.8 * mach
    material = stock_kg * price_kg * 1.25
    machining = minutes / 60 * 75
    setup = 40.0 / qty
    unit = material + machining + setup
    return {"qty": qty, "machine_minutes": round(minutes, 1), "unit_usd": round(unit, 2),
            "total_usd": round(unit * qty, 2)}


def svg(part: Part) -> str:
    """Top-view drawing with dimensions."""
    sc = 360 / max(part.length, part.width)
    w, h = part.length * sc, part.width * sc
    ox, oy = 30, 20
    if part.shape == "box":
        outline = (f'<rect x="{ox}" y="{oy}" width="{w:.1f}" height="{h:.1f}" '
                   'fill="#dfe7ee" stroke="#1d3b57" stroke-width="2"/>')
    else:
        outline = (f'<circle cx="{ox + w / 2:.1f}" cy="{oy + h / 2:.1f}" r="{w / 2:.1f}" '
                   'fill="#dfe7ee" stroke="#1d3b57" stroke-width="2"/>')
    holes = "".join(
        f'<circle cx="{ox + k.x * sc:.1f}" cy="{oy + k.y * sc:.1f}" r="{k.dia / 2 * sc:.1f}" '
        'fill="#fff" stroke="#b3261e" stroke-width="1.5"/>'
        for k in part.holes)
    label = f'{part.length:g} x {part.width:g} x {part.thickness:g} mm'
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w + 60:.0f} {h + 50:.0f}">'
            f'{outline}{holes}<text x="{ox}" y="{oy + h + 18:.0f}" font-size="12" '
            f'font-family="sans-serif" fill="#333">{label}</text></svg>')
