"""Makes the sample parts: a block with a pocket and holes, written out as a STEP B-rep."""
import math

FIELDS = {
    "length": (20, 300, "Block length"), "width": (20, 300, "Block width"), "height": (4, 100, "Block height"),
    "pocket_length": (0, 280, "Pocket length (0 = no pocket)"), "pocket_width": (0, 280, "Pocket width"),
    "pocket_depth": (0, 90, "Pocket depth"), "corner_radius": (0, 40, "Pocket corner radius"),
    "hole_dia": (0, 30, "Corner holes: diameter (0 = none)"), "hole_inset": (1, 100, "Corner holes: centre from each edge"),
    "hole_depth": (0, 90, "Corner holes: depth (0 = through)"), "centre_dia": (0, 60, "Centre hole diameter (0 = none)"),
}
SAMPLES = {
    "plate": {"name": "Mounting plate", "length": 120, "width": 80, "height": 15, "pocket_length": 70,
              "pocket_width": 44, "pocket_depth": 6, "corner_radius": 5, "hole_dia": 6.6, "hole_inset": 10,
              "hole_depth": 0, "centre_dia": 16},
    "housing": {"name": "Sensor housing", "length": 70, "width": 50, "height": 26, "pocket_length": 67.6,
                "pocket_width": 30, "pocket_depth": 25, "corner_radius": 1.5, "hole_dia": 3.2, "hole_inset": 5,
                "hole_depth": 18, "centre_dia": 0},
    "bracket": {"name": "Clamp block", "length": 90, "width": 60, "height": 30, "pocket_length": 50,
                "pocket_width": 30, "pocket_depth": 12, "corner_radius": 0, "hole_dia": 6.35, "hole_inset": 4,
                "hole_depth": 0, "centre_dia": 0},
}


class PartError(ValueError):
    pass


def check(p: dict) -> dict:
    out = {}
    for key, (lo, hi, label) in FIELDS.items():
        v = p.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            raise PartError(f"{label}: enter a number from {lo} to {hi} (field {key})")
        out[key] = round(float(v), 3)
    L, W, H = out["length"], out["width"], out["height"]
    pl, pw, d, r = (out[k] for k in ("pocket_length", "pocket_width", "pocket_depth", "corner_radius"))
    pocket = pl > 0 and pw > 0 and d > 0
    if pocket:
        if pl > L - 1 or pw > W - 1:
            raise PartError("Pocket length and width: leave at least 0.5 mm of wall on each side (pocket_length)")
        if d > H - 0.5:
            raise PartError("Pocket depth: must stay 0.5 mm short of the block height (pocket_depth)")
        if r and (2 * r > min(pl, pw) - 0.5):
            raise PartError("Pocket corner radius: must be under half the smaller pocket side (corner_radius)")
    hd, i, c = out["hole_dia"], out["hole_inset"], out["centre_dia"]
    if hd:
        if i - hd / 2 < 0.3 or i + hd / 2 > min(L, W) / 2 - 0.3:
            raise PartError("Corner holes: they break an edge or each other; change the inset or diameter (hole_inset)")
        if out["hole_depth"] > H - 0.5:
            raise PartError("Hole depth: must stay 0.5 mm short of the block height, or 0 for through (hole_depth)")
        if pocket:
            x0, y0 = (L - pl) / 2, (W - pw) / 2
            nx, ny = max(x0 + r - i, 0), max(y0 + r - i, 0)
            gap = math.hypot(nx, ny) - r if nx and ny else max(x0 - i, y0 - i)
            if gap < hd / 2 + 0.3:
                raise PartError("Corner holes: they run into the pocket; make the pocket or the holes smaller (hole_dia)")
    if c:
        room = min(pl, pw) if pocket else min(L, W) - (4 * i + 2 * hd if hd else 0)
        if c > room - 0.6:
            raise PartError("Centre hole: too wide for the space it sits in (centre_dia)")
    return out


def _circle(cx, cy, rad):
    a, b = (cx + rad, cy), (cx - rad, cy)
    return [(a, b, (cx, cy)), (b, a, (cx, cy))]


def _rounded(x0, y0, x1, y1, r):
    """Outline, counter-clockwise, as (start, end, arc centre or None)."""
    if not r:
        c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        return [(c[k], c[(k + 1) % 4], None) for k in range(4)]
    return [((x0 + r, y0), (x1 - r, y0), None), ((x1 - r, y0), (x1, y0 + r), (x1 - r, y0 + r)),
            ((x1, y0 + r), (x1, y1 - r), None), ((x1, y1 - r), (x1 - r, y1), (x1 - r, y1 - r)),
            ((x1 - r, y1), (x0 + r, y1), None), ((x0 + r, y1), (x0, y1 - r), (x0 + r, y1 - r)),
            ((x0, y1 - r), (x0, y0 + r), None), ((x0, y0 + r), (x0 + r, y0), (x0 + r, y0 + r))]


class _Step:
    def __init__(self):
        self.lines, self.points, self.verts, self.edges = [], {}, {}, {}

    def add(self, body):
        self.lines.append(f"#{len(self.lines) + 1}={body};")
        return f"#{len(self.lines)}"

    def point(self, p):
        key = tuple(round(v, 4) + 0.0 for v in p)
        if key not in self.points:
            self.points[key] = self.add(f"CARTESIAN_POINT('',({key[0]:.4f},{key[1]:.4f},{key[2]:.4f}))")
        return key

    def direction(self, d):
        return self.add(f"DIRECTION('',({d[0]:.6f},{d[1]:.6f},{d[2]:.6f}))")

    def axis(self, origin, z, x):
        key = self.point(origin)
        return self.add(f"AXIS2_PLACEMENT_3D('',{self.points[key]},{self.direction(z)},{self.direction(x)})")

    def vertex(self, p):
        key = self.point(p)
        if key not in self.verts:
            self.verts[key] = self.add(f"VERTEX_POINT('',{self.points[key]})")
        return self.verts[key]

    def edge(self, a, b, centre=None):
        """Oriented edge a to b. An arc runs counter-clockwise about +Z from a to b."""
        va, vb = self.vertex(a), self.vertex(b)
        ck = None if centre is None else self.point(centre)
        if (va, vb, ck) in self.edges:
            return self.add(f"ORIENTED_EDGE('',*,*,{self.edges[va, vb, ck]},.T.)")
        if centre is None and (vb, va, ck) in self.edges:
            return self.add(f"ORIENTED_EDGE('',*,*,{self.edges[vb, va, ck]},.F.)")
        if centre is None:
            d = [b[k] - a[k] for k in range(3)]
            n = math.sqrt(sum(v * v for v in d))
            direction = self.direction([v / n for v in d])
            vector = self.add(f"VECTOR('',{direction},1.)")
            curve = self.add(f"LINE('',{self.points[self.point(a)]},{vector})")
        else:
            rad = math.dist(a, centre)
            curve = self.add(f"CIRCLE('',{self.axis(centre, (0, 0, 1), (1, 0, 0))},{rad:.4f})")
        self.edges[va, vb, ck] = self.add(f"EDGE_CURVE('',{va},{vb},{curve},.T.)")
        return self.add(f"ORIENTED_EDGE('',*,*,{self.edges[va, vb, ck]},.T.)")

    def back(self, a, b, centre=None):
        """The edge from a to b, traversed from b to a."""
        if centre is None:
            return self.edge(b, a)
        self.edge(a, b, centre)
        use = self.lines.pop()
        ref, sense = use[:-2].split(",")[-2:]
        return self.add(f"ORIENTED_EDGE('',*,*,{ref},{'.F.' if sense == '.T.' else '.T.'})")

    def face(self, surface, sense, loops):
        bounds = []
        for k, loop in enumerate(loops):
            ring = self.add(f"EDGE_LOOP('',({','.join(loop)}))")
            bounds.append(self.add(f"{'FACE_OUTER_BOUND' if not k else 'FACE_BOUND'}('',{ring},.T.)"))
        return self.add(f"ADVANCED_FACE('',({','.join(bounds)}),{surface},.{'T' if sense else 'F'}.)")

    def plane(self, origin, normal):
        ref = (1, 0, 0) if abs(normal[0]) < 0.9 else (0, 1, 0)
        return self.add(f"PLANE('',{self.axis(origin, normal, ref)})")


def step_text(params: dict, name: str = "part") -> str:
    p = check(params)
    L, W, H = p["length"], p["width"], p["height"]
    pl, pw, d, r = (p[k] for k in ("pocket_length", "pocket_width", "pocket_depth", "corner_radius"))
    s, faces = _Step(), []
    at = lambda q, z: (q[0], q[1], z)
    arc = lambda c, z: None if c is None else (c[0], c[1], z)

    def ring(outline, z, forward=True):
        if forward:
            return [s.edge(at(a, z), at(b, z), arc(c, z)) for a, b, c in outline]
        return [s.back(at(a, z), at(b, z), arc(c, z)) for a, b, c in reversed(outline)]

    pocket = pl > 0 and pw > 0 and d > 0
    tops, bottoms, floor_holes = [], [], []
    cavities = []
    if pocket:
        x0, y0 = (L - pl) / 2, (W - pw) / 2
        cavities.append((_rounded(x0, y0, L - x0, W - y0, r), H, H - d, True))
    if p["hole_dia"]:
        i, hd, depth = p["hole_inset"], p["hole_dia"] / 2, p["hole_depth"]
        for cx, cy in ((i, i), (L - i, i), (L - i, W - i), (i, W - i)):
            cavities.append((_circle(cx, cy, hd), H, H - depth if depth else 0, bool(depth)))
    if p["centre_dia"]:
        cavities.append((_circle(L / 2, W / 2, p["centre_dia"] / 2), H - d if pocket else H, 0, False))

    for outline, top, bottom, blind in cavities:
        (floor_holes if top < H else tops).append(ring(outline, top, forward=False))
        for a, b, c in outline:
            up_a = s.edge(at(a, bottom), at(a, top))
            across = s.edge(at(a, top), at(b, top), arc(c, top))
            down_b = s.edge(at(b, top), at(b, bottom))
            if c is None:
                base = s.edge(at(b, bottom), at(a, bottom))
                dx, dy = b[0] - a[0], b[1] - a[1]
                n = math.hypot(dx, dy)
                faces.append(s.face(s.plane(at(a, bottom), (-dy / n, dx / n, 0)), True, [[up_a, across, down_b, base]]))
            else:
                base = s.back(at(a, bottom), at(b, bottom), arc(c, bottom))
                surface = s.add(f"CYLINDRICAL_SURFACE('',{s.axis(arc(c, bottom), (0, 0, 1), (1, 0, 0))},{math.dist(a, c):.4f})")
                faces.append(s.face(surface, False, [[up_a, across, down_b, base]]))
        if blind:
            inner = floor_holes if pocket and outline is cavities[0][0] else []
            faces.append((bottom, outline, inner))
        else:
            bottoms.append(ring(outline, 0))

    floors = [f for f in faces if isinstance(f, tuple)]
    faces = [f for f in faces if not isinstance(f, tuple)]
    for z, outline, inner in floors:
        faces.append(s.face(s.plane((0, 0, z), (0, 0, 1)), True, [ring(outline, z)] + inner))

    box = [(0, 0), (L, 0), (L, W), (0, W)]
    outer = [(box[k], box[(k + 1) % 4], None) for k in range(4)]
    faces.append(s.face(s.plane((0, 0, H), (0, 0, 1)), True, [ring(outer, H)] + tops))
    faces.append(s.face(s.plane((0, 0, 0), (0, 0, -1)), True, [ring(outer, 0, forward=False)] + bottoms))
    for a, b, _ in outer:
        loop = [s.edge(at(a, 0), at(b, 0)), s.edge(at(b, 0), at(b, H)), s.edge(at(b, H), at(a, H)), s.edge(at(a, H), at(a, 0))]
        n = math.dist(a, b)
        faces.append(s.face(s.plane(at(a, 0), ((b[1] - a[1]) / n, -(b[0] - a[0]) / n, 0)), True, [loop]))

    shell = s.add(f"CLOSED_SHELL('',({','.join(faces)}))")
    solid = s.add(f"MANIFOLD_SOLID_BREP('{name}',{shell})")
    mm = s.add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    rad = s.add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    sr = s.add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    tol = s.add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-03),{mm},'distance_accuracy_value','')")
    ctx = s.add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({tol}))"
                f"GLOBAL_UNIT_ASSIGNED_CONTEXT(({mm},{rad},{sr}))REPRESENTATION_CONTEXT('',''))")
    origin = s.axis((0, 0, 0), (0, 0, 1), (1, 0, 0))
    shape = s.add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',({origin},{solid}),{ctx})")
    app = s.add("APPLICATION_CONTEXT('automotive design')")
    prod_ctx = s.add(f"PRODUCT_CONTEXT('',{app},'mechanical')")
    prod = s.add(f"PRODUCT('{name}','{name}','',({prod_ctx}))")
    form = s.add(f"PRODUCT_DEFINITION_FORMATION('','',{prod})")
    def_ctx = s.add(f"PRODUCT_DEFINITION_CONTEXT('part definition',{app},'design')")
    definition = s.add(f"PRODUCT_DEFINITION('design','',{form},{def_ctx})")
    pds = s.add(f"PRODUCT_DEFINITION_SHAPE('','',{definition})")
    s.add(f"SHAPE_DEFINITION_REPRESENTATION({pds},{shape})")
    head = ("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('made-up sample part'),'2;1');\n"
            f"FILE_NAME('{name}.step','',(''),(''),'','','');\nFILE_SCHEMA(('AUTOMOTIVE_DESIGN'));\nENDSEC;\nDATA;\n")
    return head + "\n".join(s.lines) + "\nENDSEC;\nEND-ISO-10303-21;\n"
