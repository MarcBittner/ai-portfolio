"""Reads the B-rep of a STEP (ISO 10303-21) file: faces bounded by lines and circles on planes and cylinders."""
import math
import re
from collections import Counter

from app.geom import add, cross, dot, mul, sub, unit

MAX_BYTES, MAX_ENTITIES, MAX_FACES, MAX_EDGE_USES = 400_000, 20_000, 500, 4_000
SEGMENT = math.radians(7.5)
TOKEN = re.compile(r"\s*(?:('(?:[^']|'')*')|(#\d+)|(\.[A-Z0-9_]+\.)|([-+]?\d+(?:\.\d*)?(?:[Ee][-+]?\d+)?)|([A-Z_][A-Z0-9_]*)|([(),$*]))")


class StepError(ValueError):
    pass


class Ref(str):
    pass


def _args(text):
    pos, stack, last = 0, [[]], None
    text = text.rstrip()
    while pos < len(text):
        m = TOKEN.match(text, pos)
        if not m:
            raise StepError("unreadable text in an entity")
        pos = m.end()
        string, ref, enum, number, word, mark = m.groups()
        if mark == "(":
            stack.append([])
            if len(stack) > 12:
                raise StepError("entity nested too deeply")
            if last:
                stack[-1].append(("type", last))
                last = None
        elif mark == ")":
            done = stack.pop()
            if not stack:
                raise StepError("unbalanced brackets")
            stack[-1].append(done)
        elif string is not None:
            stack[-1].append(string[1:-1])
        elif ref:
            stack[-1].append(Ref(ref))
        elif enum:
            stack[-1].append(enum)
        elif number:
            stack[-1].append(float(number))
        elif word:
            last = word
        elif mark in "$*":
            stack[-1].append(None)
    return stack[0]


def _entities(text):
    if len(text) > MAX_BYTES:
        raise StepError(f"file is over {MAX_BYTES // 1000} kB")
    if "ISO-10303-21" not in text or "DATA;" not in text:
        raise StepError("not a STEP file: no ISO-10303-21 header and DATA section")
    data = re.sub(r"/\*.*?(?:\*/|$)", " ", text.split("DATA;", 1)[1], flags=re.S)
    out, ended, closed = {}, False, False
    for stmt in re.findall(r"(?:'(?:[^']|'')*'|[^;'])+", data):
        if stmt.strip() == "ENDSEC":
            ended = True
        if ended:
            closed = closed or stmt.strip() == "END-ISO-10303-21"
            continue
        m = re.match(r"\s*(#\d+)\s*=\s*([A-Z0-9_]*)\s*(\(.*\))\s*$", stmt, re.S)
        if not m:
            continue
        out[m.group(1)] = (m.group(2), m.group(3))
        if len(out) > MAX_ENTITIES:
            raise StepError(f"more than {MAX_ENTITIES} entities")
    if not closed:
        raise StepError("the file has no end (ENDSEC of DATA, then END-ISO-10303-21): it was cut off or only partly saved")
    used = {r for _, body in out.values() for r in re.findall(r"#\d+", re.sub(r"'(?:[^']|'')*'", "", body))}
    if used - out.keys():
        raise StepError(f"part of the file is missing: it points to {_some(used - out.keys())}, not in the file")
    return out


def _some(refs):
    refs = sorted(refs, key=lambda r: int(r[1:]))
    return ", ".join(refs[:5]) + (f" and {len(refs) - 5} more" if len(refs) > 5 else "")


class Model:
    def __init__(self, text):
        self.raw, self.cache = _entities(text), {}
        units = " ".join(body for kind, body in self.raw.values() if "LENGTH_UNIT" in body or "CONVERSION" in kind)
        if "'INCH'" in units.upper():
            self.scale, self.units = 25.4, "inch, converted to mm"
        elif ".MILLI." in units:
            self.scale, self.units = 1.0, "mm"
        elif ".METRE." in units and ".CENTI." not in units:
            self.scale, self.units = 1000.0, "metre, converted to mm"
        elif ".CENTI." in units:
            self.scale, self.units = 10.0, "cm, converted to mm"
        else:
            self.scale, self.units = 1.0, "no unit in the file, read as mm"
        self.edge_uses = 0

    def get(self, ref, *kinds):
        if ref not in self.raw:
            raise StepError(f"reference {ref} is missing")
        kind, body = self.raw[ref]
        if kinds and kind not in kinds:
            raise StepError(f"{ref} is {kind or 'a complex entity'}, expected {kinds[0]}")
        if ref not in self.cache:
            self.cache[ref] = _args(body)[0]
        return self.cache[ref]

    def point(self, ref):
        return tuple(v * self.scale for v in self.get(ref, "CARTESIAN_POINT")[1])

    def vertex(self, ref):
        return self.point(self.get(ref, "VERTEX_POINT")[1])

    def direction(self, ref, default):
        return unit(tuple(self.get(ref, "DIRECTION")[1])) if ref else default

    def axis(self, ref):
        a = self.get(ref, "AXIS2_PLACEMENT_3D")
        origin, z = self.point(a[1]), self.direction(a[2], (0.0, 0.0, 1.0))
        x = self.direction(a[3], (1.0, 0.0, 0.0) if abs(z[0]) < 0.9 else (0.0, 1.0, 0.0))
        x = unit(sub(x, mul(z, dot(x, z))))
        return origin, z, x

    def edge(self, ref):
        """Points from the first vertex of the edge to its second, and the circle if it is one."""
        e = self.get(ref, "EDGE_CURVE")
        start, end, curve, same = self.vertex(e[1]), self.vertex(e[2]), e[3], e[4] == ".T."
        kind = self.raw.get(curve, ("",))[0]
        if kind in ("SURFACE_CURVE", "SEAM_CURVE", "INTERSECTION_CURVE"):
            curve = self.get(curve)[1]
            kind = self.raw.get(curve, ("",))[0]
        if kind == "CIRCLE":
            c = self.get(curve)
            origin, z, x = self.axis(c[1])
            radius, y = c[2] * self.scale, cross(z, x)
            angle = lambda p: math.atan2(dot(sub(p, origin), y), dot(sub(p, origin), x))
            a0, a1 = angle(start), angle(end)
            sweep = (a1 - a0 if same else a0 - a1) % (2 * math.pi)
            if sweep < 1e-6:
                sweep = 2 * math.pi
            n = max(1, round(sweep / SEGMENT))
            step = (sweep if same else -sweep) / n
            pts = [add(origin, add(mul(x, radius * math.cos(a0 + step * k)), mul(y, radius * math.sin(a0 + step * k))))
                   for k in range(n + 1)]
            return pts, {"centre": origin, "axis": z, "radius": radius, "sweep": sweep}, "circle"
        return [start, end], None, "line" if kind == "LINE" else "curve"

    def faces(self):
        refs = [ref for ref, (kind, _) in self.raw.items() if kind in ("ADVANCED_FACE", "FACE_SURFACE")]
        if not refs:
            raise StepError("no faces found: the file has no solid or surface B-rep")
        if len(refs) > MAX_FACES:
            raise StepError(f"more than {MAX_FACES} faces; this demo reads single parts")
        faces = [self.face(ref) for ref in refs]
        self.check_solid(faces)
        return faces

    def check_solid(self, faces):
        shells = [ref for ref, (kind, _) in self.raw.items() if kind == "CLOSED_SHELL"]
        if not shells:
            raise StepError("the faces do not close to a solid: the file has no closed shell")
        loose = {f["id"] for f in faces} - {r for ref in shells for r in self.get(ref)[1]}
        if loose:
            raise StepError(f"the faces do not close to a solid: {_some(loose)} left out of the shell")
        uses = Counter(e["edge"] for f in faces for loop in f["loops"] for e in loop["edges"])
        gaps = [edge for edge, n in uses.items() if n != 2]
        if gaps:
            raise StepError(f"the faces do not close to a solid: edges {_some(gaps)} do not join two faces")

    def face(self, ref):
        f = self.get(ref)
        kind = self.raw.get(f[2], ("",))[0]
        face = {"id": ref, "kind": "other", "surface": kind.replace("_", " ").lower() or "complex surface",
                "same": f[3] == ".T.", "loops": []}
        if kind == "PLANE":
            origin, z, _ = self.axis(self.get(f[2])[1])
            face.update(kind="plane", origin=origin, axis=z)
        elif kind == "CYLINDRICAL_SURFACE":
            s = self.get(f[2])
            origin, z, x = self.axis(s[1])
            face.update(kind="cylinder", origin=origin, axis=z, ref=x, radius=s[2] * self.scale)
        for bound in f[1]:
            b = self.get(bound, "FACE_BOUND", "FACE_OUTER_BOUND")
            if self.raw.get(b[1], ("",))[0] != "EDGE_LOOP":
                continue
            loop = []
            for oriented in self.get(b[1])[1]:
                o = self.get(oriented, "ORIENTED_EDGE")
                self.edge_uses += 1
                if self.edge_uses > MAX_EDGE_USES:
                    raise StepError("too many edges; this demo reads single parts")
                pts, circle, curve = self.edge(o[3])
                forward = (o[4] == ".T.") == (b[2] == ".T.")
                loop.append({"edge": o[3], "pts": pts if forward else pts[::-1], "circle": circle, "curve": curve})
            if b[2] != ".T.":
                loop.reverse()
            face["loops"].append({"outer": self.raw[bound][0] == "FACE_OUTER_BOUND", "edges": loop})
        if not face["loops"]:
            face["kind"] = "other"
        return face


def read(text):
    try:
        model = Model(text)
        return model.faces(), model.units
    except StepError:
        raise
    except (IndexError, TypeError, ValueError, KeyError, AttributeError, OverflowError) as exc:
        raise StepError(f"the file is not shaped as expected ({type(exc).__name__})") from None
