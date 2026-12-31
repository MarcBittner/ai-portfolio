"""Features, measures, tolerances, manufacturability findings and a process plan, each tied to face ids."""
import math
import time

from app import draw, mesh, step
from app.geom import add, cross, dot, mul, norm, ray, sub, unit

MAX_TRIS = 4_000
THICKNESS_SECONDS = 4.0
AXIS_Z = (0.0, 0.0, 1.0)
# ISO 2768-1 medium: (up to mm, plus or minus mm)
LINEAR = ((3, 0.1), (6, 0.1), (30, 0.2), (120, 0.3), (400, 0.5), (1000, 0.8), (2000, 1.2))
RADII = ((3, 0.2), (6, 0.5), (1e9, 1.0))
RULES = {
    "wall": (1.5, "Material between two surfaces is at least 1.5 mm"),
    "deep_hole": (4.0, "Hole depth is at most 4 times its diameter"),
    "small_hole": (2.0, "Hole diameter is at least 2 mm"),
    "deep_pocket": (6.0, "Pocket depth is at most 6 times its corner radius"),
    "sharp": (0.0, "No square inside corner along the tool axis: a round cutter cannot make one"),
    "drill": (0.0, "Hole diameter is a metric drill step: 0.1 mm up to 10 mm, 0.5 mm above"),
}
END_MILLS = (20, 16, 12, 10, 8, 6, 5, 4, 3, 2.5, 2, 1.5, 1)


def tolerance(value, table=LINEAR):
    if value < 0.5:
        return None
    return next((t for top, t in table if value <= top), None)


def _r(v, n=3):
    return round(v, n) + 0.0


def _direction(v):
    names = {0: "X", 1: "Y", 2: "Z"}
    for k in range(3):
        if abs(v[k]) > 0.999:
            return ("+" if v[k] > 0 else "-") + names[k]
    return "slanted"


def _exit(groups, own, s, inward, limit):
    """Nearest (distance, place, face) along the ray among triangles facing with it; boxes rule most out before the exact test."""
    sx, sy, sz = s
    x0, y0, z0 = (abs(v) < 1e-6 for v in inward)
    moving = [(k, s[k], 1 / inward[k]) for k in range(3) if abs(inward[k]) >= 1e-6]
    best = None
    for n, group in groups.items():
        if dot(n, inward) < 0.97:
            continue
        for i, fid, tri, ax, bx, ay, by, az, bz in group:
            if (x0 and not ax - 1e-6 <= sx <= bx + 1e-6 or y0 and not ay - 1e-6 <= sy <= by + 1e-6
                    or z0 and not az - 1e-6 <= sz <= bz + 1e-6 or fid == own):
                continue
            near, far = -1e-3, (limit if best is None else best[0]) + 1e-3
            for k, o, inv in moving:
                lo, hi = (ax, ay, az)[k], (bx, by, bz)[k]
                p, q = (lo - 1e-3 - o) * inv, (hi + 1e-3 - o) * inv
                if p > q:
                    p, q = q, p
                near, far = max(near, p), min(far, q)
            if near > far:
                continue
            t = ray(s, inward, tri)
            if t is not None and t <= limit and (best is None or (t, i) < best[:2]):
                best = (t, i, fid)
    return best


def _thickness(faces, tris, limit):
    """Shoots from each face into the material; keeps the shortest exit through a near-parallel surface, per face pair.

    Returns the pairs and whether every face was reached within the time budget."""
    flat, count = {}, 0
    for f in faces:
        for t in tris[f["id"]]:
            n = unit(cross(sub(t[1], t[0]), sub(t[2], t[0])))
            flat.setdefault(n, []).append((count, f["id"], t, *mesh.box(t)))
            count += 1
    found, deadline = {}, time.monotonic() + THICKNESS_SECONDS
    for f in faces:
        samples = []
        own = tris[f["id"]]
        for t in own:
            samples.append(mul(add(add(t[0], t[1]), t[2]), 1 / 3))
        if f["kind"] == "cylinder":
            samples += [mul(add(t[0], t[2]), 0.5) for t in own] + [mul(add(t[0], t[1]), 0.5) for t in own]
        for s in samples:
            if time.monotonic() > deadline:
                return found, False
            if f["kind"] == "cylinder":
                d = sub(s, f["origin"])
                axial = mul(f["axis"], dot(d, f["axis"]))
                s = add(add(f["origin"], axial), mul(unit(sub(d, axial)), f["radius"]))
            inward = mul(mesh.normal_at(f, s), -1)
            best = _exit(flat, f["id"], s, inward, limit)
            if best:
                pair = tuple(sorted((f["id"], best[2]), key=lambda x: int(x[1:])))
                if pair not in found or best[0] < found[pair]:
                    found[pair] = best[0]
    return found, True


def _edges(faces):
    out = {}
    for f in faces:
        for loop in f["loops"]:
            for e in loop["edges"]:
                out.setdefault(e["edge"], []).append((f, e))
    return out


def _corners(edges):
    """Concave edges between two faces that meet at an angle."""
    out = []
    for eid, uses in edges.items():
        if len(uses) != 2 or uses[0][0]["kind"] == "other" or uses[1][0]["kind"] == "other":
            continue
        (a, e), (b, _) = uses
        pts = e["pts"]
        k = (len(pts) - 1) // 2
        p = mul(add(pts[k], pts[k + 1]), 0.5)
        t = unit(sub(pts[k + 1], pts[k]))
        na, nb = mesh.normal_at(a, p), mesh.normal_at(b, p)
        if dot(nb, cross(na, t)) > 0.2:
            out.append({"edge": eid, "faces": [a["id"], b["id"]], "direction": t, "a": a, "b": b,
                        "curve": e["curve"], "points": pts})
    return out


def _cylinders(faces):
    groups = {}
    for f in faces:
        if f["kind"] != "cylinder":
            continue
        z = f["axis"] if max(f["axis"], key=abs) > 0 else mul(f["axis"], -1)
        foot = sub(f["origin"], mul(z, dot(f["origin"], z)))
        key = (tuple(_r(v, 2) for v in z), tuple(_r(v, 2) for v in foot), _r(f["radius"]), f["same"])
        groups.setdefault(key, []).append(f)
    out = []
    for (z, foot, radius, outward), members in groups.items():
        heights, sweeps = [], {}
        for f in members:
            for loop in f["loops"]:
                for e in loop["edges"]:
                    hs = [dot(p, z) for p in e["pts"]]
                    heights += hs
                    if e["circle"]:
                        h = _r(hs[0], 2)
                        sweeps[h] = sweeps.get(h, 0) + e["circle"]["sweep"]
        if not heights or not sweeps:
            continue
        lo, hi = min(heights), max(heights)
        out.append({"faces": [f["id"] for f in members], "axis": z, "foot": foot, "radius": radius,
                    "inward": not outward, "low": lo, "high": hi, "sweep": math.degrees(max(sweeps.values()))})
    return out


def _floor_under(faces, cyl):
    """A flat disc closing one end of a hole, and which end."""
    for f in faces:
        if f["kind"] != "plane" or len(f["loops"]) != 1:
            continue
        edges = f["loops"][0]["edges"]
        if all(e["circle"] and abs(e["circle"]["radius"] - cyl["radius"]) < 1e-3
               and norm(cross(sub(e["circle"]["centre"], cyl["foot"]), cyl["axis"])) < 1e-2 for e in edges):
            return f, dot(f["origin"], cyl["axis"])
    return None, None


def analyze(text):
    faces, units = step.read(text)
    tris, total = {}, 0
    for f in faces:
        tris[f["id"]] = mesh.triangles(f)
        total += len(tris[f["id"]])
        if total > MAX_TRIS:
            raise step.StepError(f"too much detail for this demo (over {MAX_TRIS} triangles)")
    points = [p for f in faces for loop in f["loops"] for e in loop["edges"] for p in e["pts"]]
    if not points:
        raise step.StepError("no face boundary could be read")
    low = tuple(min(p[k] for p in points) for k in range(3))
    high = tuple(max(p[k] for p in points) for k in range(3))
    size = tuple(high[k] - low[k] for k in range(3))
    read = [f for f in faces if tris[f["id"]]]
    unread = {}
    for f in faces:
        if not tris[f["id"]]:
            label = f["surface"] if f["kind"] == "other" else f"trimmed {f['surface']}"
            unread.setdefault(label, []).append(f["id"])
    edges = _edges(faces)
    closed = all(len(u) == 2 for u in edges.values()) and not unread
    volume = None
    if closed:
        volume = sum(dot(a, cross(b, c)) for t in tris.values() for a, b, c in t) / 6

    measures, features, findings = [], [], []

    def measure(name, value, face_ids, table=LINEAR, unit_="mm"):
        t = tolerance(value, table)
        measures.append({"id": f"M{len(measures) + 1}", "name": name, "value": _r(value), "unit": unit_,
                         "tolerance": t, "faces": face_ids})
        return measures[-1]["id"]

    def finding(rule, severity, text_, face_ids, value=None):
        findings.append({"id": f"F{len(findings) + 1}", "rule": rule, "severity": severity, "text": text_,
                         "faces": face_ids, "value": None if value is None else _r(value, 2)})

    def extreme(k, v):
        return [f["id"] for f in read if f["kind"] == "plane" and abs(f["axis"][k]) > 0.999
                and abs(f["origin"][k] - v) < 1e-3]

    for k, name in enumerate(("Overall length (X)", "Overall width (Y)", "Overall height (Z)")):
        measure(name, size[k], extreme(k, low[k]) + extreme(k, high[k]))

    corners = _corners(edges)
    holes = []
    for cyl in sorted(_cylinders(faces), key=lambda c: (-c["inward"], -c["radius"], c["foot"])):
        dia, depth = 2 * cyl["radius"], cyl["high"] - cyl["low"]
        along_z = abs(cyl["axis"][2]) > 0.999
        if cyl["sweep"] > 359:
            if not cyl["inward"]:
                features.append({"type": "boss", "faces": cyl["faces"], "diameter": _r(dia), "height": _r(depth)})
                measure("Boss diameter", dia, cyl["faces"])
                continue
            disc, where = _floor_under(faces, cyl)
            opening = None
            if disc:
                opening = _direction(mul(cyl["axis"], 1 if abs(where - cyl["low"]) < abs(where - cyl["high"]) else -1))
            holes.append({"type": "hole", "faces": cyl["faces"] + ([disc["id"]] if disc else []), "diameter": _r(dia),
                          "depth": _r(depth), "through": not disc, "axis": _direction(cyl["axis"]),
                          "opens": opening or _direction(cyl["axis"]),
                          "centre": [_r(cyl["foot"][k] + cyl["axis"][k] * cyl["high"]) for k in range(3)]})
        elif cyl["inward"]:
            features.append({"type": "inside corner radius" if along_z else "inside radius", "faces": cyl["faces"],
                             "radius": _r(cyl["radius"]), "height": _r(depth)})
        else:
            features.append({"type": "outside radius", "faces": cyl["faces"], "radius": _r(cyl["radius"])})

    groups = {}
    for h in holes:
        groups.setdefault((h["diameter"], h["depth"], h["through"], h["opens"]), []).append(h)
    for (dia, depth, through, _), members in groups.items():
        ids = [i for h in members for i in h["faces"]]
        many = f"{len(members)} holes" if len(members) > 1 else "Hole"
        kind = "through" if through else "blind"
        measure(f"{many} diameter", dia, ids)
        measure(f"{many} depth ({kind})", depth, ids)
        if depth / dia > RULES["deep_hole"][0]:
            finding("deep_hole", "warn", f"{many} of {dia:g} mm go {depth:g} mm deep, {depth / dia:.1f} diameters: "
                    "needs peck drilling and may drift.", ids, depth / dia)
        if dia < RULES["small_hole"][0]:
            finding("small_hole", "warn", f"{many} of {dia:g} mm: small drills break easily.", ids, dia)
        stepped = dia * (10 if dia <= 10 else 2)
        if abs(stepped - round(stepped)) > 1e-3:
            finding("drill", "note", f"{dia:g} mm is not a drill step: it means a special drill or interpolating "
                    "with an end mill.", ids, dia)
    features = holes + features

    radii = {}
    for f in features:
        if f["type"] == "inside corner radius":
            radii.setdefault(f["radius"], []).extend(f["faces"])
    for radius, ids in radii.items():
        measure("Inside corner radius", radius, ids, RADII)

    by_id = {f["id"]: f for f in faces}
    pockets = []
    for f in read:
        if f["kind"] != "plane" or len(f["loops"]) < 1:
            continue
        n = mesh.normal_at(f, f["origin"])
        if abs(n[2]) < 0.999:
            continue
        outer = max(f["loops"], key=lambda lp: _span(lp))
        outer_edges = {e["edge"] for e in outer["edges"]}
        walls = [w for c in corners if c["edge"] in outer_edges and f["id"] in c["faces"]
                 for w in c["faces"] if w != f["id"]]
        if len(walls) < len(outer_edges) or not walls:
            continue
        if all(e["circle"] for e in outer["edges"]) and len({_r(e["circle"]["radius"]) for e in outer["edges"]}) == 1:
            continue
        floor = f["origin"][2]
        rim = [p[2] * n[2] for w in walls for lp in by_id[w]["loops"] for e in lp["edges"] for p in e["pts"]]
        depth = max(rim) - floor * n[2]
        box = [p for e in outer["edges"] for p in e["pts"]]
        span = [max(p[k] for p in box) - min(p[k] for p in box) for k in (0, 1)]
        ids = [f["id"], *dict.fromkeys(walls)]
        pockets.append({"type": "pocket", "faces": ids, "length": _r(span[0]), "width": _r(span[1]),
                        "depth": _r(depth), "opens": _direction(n), "floor": f["id"]})
    for p in pockets:
        measure("Pocket length", p["length"], p["faces"])
        measure("Pocket width", p["width"], p["faces"])
        measure("Pocket depth", p["depth"], p["faces"])
        inner = [f for f in features if f["type"] == "inside corner radius" and set(f["faces"]) & set(p["faces"])]
        if inner:
            small = min(f["radius"] for f in inner)
            p["corner_radius"] = small
            ratio = p["depth"] / small
            if ratio > RULES["deep_pocket"][0]:
                finding("deep_pocket", "fail", f"Pocket {p['depth']:g} mm deep with {small:g} mm corners, {ratio:.0f} to 1: "
                        "the cutter that fits the corner is too long and thin for the depth.",
                        [i for f in inner if f["radius"] == small for i in f["faces"]] + [p["floor"]], ratio)
    features += pockets

    for c in corners:
        if c["curve"] == "line" and abs(c["direction"][2]) > 0.999 and c["a"]["kind"] == c["b"]["kind"] == "plane":
            length = math.dist(c["points"][0], c["points"][-1])
            finding("sharp", "fail", f"Square inside corner, {length:g} mm tall: needs a radius, a relief cut or "
                    "spark erosion.", c["faces"], 0)

    groups_of = {i: f["faces"] for f in features if f["type"] == "hole" for i in f["faces"]}
    seen = set()
    thin, complete = _thickness(read, tris, max(size))
    for pair, value in sorted(thin.items(), key=lambda kv: kv[1]):
        sides = [groups_of.get(i, [i]) for i in pair]
        key = tuple(sorted(s[0] for s in sides))
        if key in seen:
            continue
        ids = list(dict.fromkeys(sides[0] + sides[1]))
        if not seen:
            measure("Thinnest material", value, ids)
        seen.add(key)
        if value < RULES["wall"][0] - 1e-6:
            same = next((f for f in findings if f["rule"] == "wall" and f["value"] == _r(value, 2)
                         and set(f["faces"]) & set(ids)), None)
            if same:
                same["faces"] += [i for i in ids if i not in same["faces"]]
                same["text"] = f"Only {value:.2f} mm of material across faces {', '.join(same['faces'])}."
            elif len([f for f in findings if f["rule"] == "wall"]) < 12:
                finding("wall", "fail", f"Only {value:.2f} mm of material between face {pair[0]} and face {pair[1]}.",
                        ids, value)

    findings.sort(key=lambda f: ("fail", "warn", "note").index(f["severity"]))
    for k, f in enumerate(findings):
        f["id"] = f"F{k + 1}"
    for k, f in enumerate(features):
        f["id"] = f"G{k + 1}"

    checks = []
    for rule, (limit, label) in RULES.items():
        hits = [f["id"] for f in findings if f["rule"] == rule]
        checks.append({"rule": rule, "label": label, "limit": limit, "findings": hits})

    face_list = [{"id": f["id"], "surface": f["surface"],
                  "normal": [_r(v) for v in mesh.normal_at(f, f["origin"])] if f["kind"] == "plane" else None,
                  "radius": _r(f["radius"]) if f["kind"] == "cylinder" else None,
                  "tris": [_r(v) for t in tris[f["id"]] for p in t for v in p]} for f in faces]
    lines = [{"edge": eid, "points": [[_r(v) for v in p] for p in uses[0][1]["pts"]]} for eid, uses in edges.items()]
    return {
        "units": units, "size": [_r(v) for v in size], "low": [_r(v) for v in low], "high": [_r(v) for v in high],
        "volume_mm3": None if volume is None else _r(volume, 1), "closed": closed, "thickness_complete": complete,
        "drawing": draw.svg(faces, edges, tris, low, high, features, pockets),
        "unread": [{"surface": k, "faces": v} for k, v in unread.items()],
        "faces": face_list, "edges": lines, "features": features, "measures": measures, "findings": findings,
        "checks": checks, "plan": plan(features, findings, size, volume, unread),
    }


def _span(loop):
    pts = [p for e in loop["edges"] for p in e["pts"]]
    return math.prod(max(p[k] for p in pts) - min(p[k] for p in pts) + 1e-9 for k in (0, 1))


def plan(features, findings, size, volume, unread):
    stock = [math.ceil(size[0] + 4), math.ceil(size[1] + 4), math.ceil(size[2] + 3)]
    steps = []
    blocked = {i for f in findings if f["severity"] == "fail" for i in f["faces"]}

    def op(setup, what, tool, face_ids, why):
        steps.append({"n": len(steps) + 1, "setup": setup, "op": what, "tool": tool, "faces": face_ids, "why": why,
                      "hold": [f["id"] for f in findings if f["severity"] == "fail" and set(f["faces"]) & set(face_ids)]})

    op("1: top up", "Saw stock, clamp, face the top and mill the outline", "face mill, 12 mm end mill", [],
       f"stock {stock[0]} x {stock[1]} x {stock[2]} mm, from the measured size")
    later = []
    for f in features:
        if f["type"] == "pocket":
            radius = f.get("corner_radius")
            mill = next((d for d in END_MILLS if radius and d <= 2 * radius), None)
            tool = f"{mill:g} mm end mill" if mill else "no round cutter fits the corner"
            entry = ("1: top up" if f["opens"] == "+Z" else "2: flipped", "Rough and finish the pocket", tool, f["faces"],
                     f"{f['depth']:g} mm deep" + (f", corner radius {radius:g} mm" if radius else ""))
            later.append(entry) if f["opens"] != "+Z" else op(*entry)
    for f in features:
        if f["type"] != "hole":
            continue
        setup = "1: top up" if f["opens"] in ("+Z", "-Z") and (f["through"] or f["opens"] == "+Z") else \
            "2: flipped" if f["opens"] == "-Z" else "3: on its side"
        tool = f"spot drill, then {f['diameter']:g} mm drill" + (", peck cycle" if f["depth"] / f["diameter"] > 4 else "")
        entry = (setup, "Drill " + ("through" if f["through"] else "to depth"), tool, f["faces"],
                 f"{f['diameter']:g} mm, {f['depth']:g} mm deep")
        if setup == "1: top up":
            op(*entry)
        else:
            later.append(entry)
    for entry in later:
        op(*entry)
    op("last: flipped", "Face the bottom to height, deburr", "face mill", [], f"height {size[2]:g} mm")
    op("last: flipped", "Inspect the listed measures", "caliper, gauge pins, CMM", sorted(blocked), "against the tolerances")
    removed = None if volume is None else _r(100 * (1 - volume / (stock[0] * stock[1] * stock[2])), 1)
    return {"stock_mm": stock, "removed_percent": removed, "steps": steps,
            "note": "A draft from the features read, not a released routing: no feeds, speeds or times."
                    + (" Some faces were not read, so steps may be missing." if unread else "")}


def record(a):
    """The same result as plain text, for a model to read."""
    out = [f"PART: {a['size'][0]} x {a['size'][1]} x {a['size'][2]} mm"
           + (f", volume {a['volume_mm3']} mm3" if a["volume_mm3"] else ", volume not computed")
           + f". {len(a['faces'])} faces. Units: {a['units']}."]
    for u in a["unread"]:
        out.append(f"NOT READ: {len(u['faces'])} face(s), {u['surface']}: {' '.join(u['faces'])}")
    out.append("FEATURES")
    for f in a["features"]:
        rest = ", ".join(f"{k} {v}" for k, v in f.items() if k not in ("type", "faces", "id", "floor"))
        out.append(f"  {f['id']} {f['type']}: {rest}. faces {' '.join(f['faces'])}")
    out.append("MEASURES (tolerance: ISO 2768-1 medium)")
    for m in a["measures"]:
        t = f" +/- {m['tolerance']}" if m["tolerance"] else ""
        out.append(f"  {m['id']} {m['name']}: {m['value']}{t} mm. faces {' '.join(m['faces'])}")
    out.append("MANUFACTURABILITY")
    for f in a["findings"]:
        out.append(f"  {f['id']} {f['severity'].upper()} {f['text']} faces {' '.join(f['faces'])}")
    if not a["thickness_complete"]:
        out.append("  THICKNESS CHECK INCOMPLETE: the part is too detailed for this demo's time limit")
    if not a["findings"]:
        out.append("  no rule broken in the faces read; the faces not read are not covered" if a["unread"] else "  no rule broken")
    out.append("PROCESS PLAN (draft)")
    for s in a["plan"]["steps"]:
        out.append(f"  {s['n']}. setup {s['setup']}: {s['op']} ({s['tool']}); {s['why']}"
                   + (f"; faces {' '.join(s['faces'])}" if s["faces"] else "")
                   + (f"; ON HOLD: {' '.join(s['hold'])}" if s["hold"] else ""))
    return "\n".join(out)
