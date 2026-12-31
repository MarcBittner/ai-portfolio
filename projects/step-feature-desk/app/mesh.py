"""Triangles for planar faces (ear clipping with holes) and for untrimmed cylinder bands."""
import math

from app.geom import add, cross, dot, mul, sub, unit

MAX_FACE_POINTS = 600


def loop_points(loop):
    pts = []
    for e in loop["edges"]:
        pts.extend(e["pts"][:-1])
    return pts


def _area(p):
    return sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p))) / 2


def _turn(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _crosses(a, b, c, d):
    return _turn(a, b, c) * _turn(a, b, d) < -1e-12 and _turn(c, d, a) * _turn(c, d, b) < -1e-12


def _bridge(outer, holes):
    for hole in sorted(holes, key=lambda h: -max(p[0] for p in h)):
        i = max(range(len(hole)), key=lambda k: hole[k][0])
        m = hole[i]
        rings = [outer, *holes]
        for j in sorted(range(len(outer)), key=lambda k: math.dist(outer[k][:2], m[:2])):
            v = outer[j]
            clear = not any(_crosses(m, v, r[k - 1], r[k]) for r in rings for k in range(len(r)))
            # the bridge must leave v into the face, which matters where v already carries a bridge
            a, b = outer[j - 1], outer[(j + 1) % len(outer)]
            left1, left2 = _turn(a, v, m) > 0, _turn(v, b, m) > 0
            inside = (left1 and left2) if _turn(a, v, b) > 0 else (left1 or left2)
            if clear and inside:
                outer = outer[:j + 1] + hole[i:] + hole[:i + 1] + outer[j:]
                break
    return outer


def _ears(ring):
    idx, tris = list(range(len(ring))), []
    stuck = 0
    k = 0
    while len(idx) > 3 and stuck <= len(idx):
        n = len(idx)
        i, j, m = idx[(k - 1) % n], idx[k % n], idx[(k + 1) % n]
        a, b, c = ring[i], ring[j], ring[m]
        ear = _turn(a, b, c) > 1e-10
        if ear:
            for q in idx:
                p = ring[q]
                if p not in (a, b, c) and _turn(a, b, p) >= -1e-10 and _turn(b, c, p) >= -1e-10 and _turn(c, a, p) >= -1e-10:
                    ear = False
                    break
        if ear:
            tris.append((i, j, m))
            idx.pop(k % n)
            stuck = 0
        else:
            k += 1
            stuck += 1
            if stuck == len(idx):
                flat = next((t for t in range(len(idx)) if abs(_turn(ring[idx[t - 1]], ring[idx[t]], ring[idx[(t + 1) % len(idx)]])) <= 1e-10), None)
                if flat is not None:
                    idx.pop(flat)
                    stuck = 0
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


def normal_at(face, point):
    """Outward normal of the solid at a point of the face."""
    if face["kind"] == "plane":
        n = face["axis"]
    else:
        d = sub(point, face["origin"])
        n = unit(sub(d, mul(face["axis"], dot(d, face["axis"]))))
    return n if face["same"] else mul(n, -1)


def box(points):
    """(min x, max x, min y, max y, min z, max z)."""
    xs, ys, zs = zip(*points)
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def triangles(face):
    """List of (a, b, c) points, wound counter-clockwise seen from outside; empty if the face is not supported."""
    if face["kind"] == "plane":
        n = normal_at(face, face["origin"])
        u = unit(cross((0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0), n))
        v = cross(n, u)
        rings = []
        for loop in face["loops"]:
            pts = loop_points(loop)
            if len(pts) >= 3:
                rings.append([(dot(p, u), dot(p, v), p) for p in pts])
        if not rings or sum(map(len, rings)) > MAX_FACE_POINTS:
            return []
        rings.sort(key=lambda r: -abs(_area(r)))
        outer = rings[0] if _area(rings[0]) > 0 else rings[0][::-1]
        holes = [r if _area(r) < 0 else r[::-1] for r in rings[1:]]
        ring = _bridge(outer, holes)
        return [(ring[i][2], ring[j][2], ring[k][2]) for i, j, k in _ears(ring)]
    if face["kind"] == "cylinder":
        return _band(face)
    return []


def _band(face):
    o, z, x = face["origin"], face["axis"], face["ref"]
    y = cross(z, x)
    pts = [p for loop in face["loops"] for e in loop["edges"] for p in e["pts"]]
    heights = [dot(sub(p, o), z) for p in pts]
    lo, hi = min(heights), max(heights)
    if any(min(h - lo, hi - h) > 1e-3 and e["circle"] for loop in face["loops"] for e in loop["edges"]
           for h in [dot(sub(e["pts"][0], o), z)]):
        return []
    arcs = []
    for loop in face["loops"]:
        for e in loop["edges"]:
            if not e["circle"] or abs(dot(sub(e["pts"][0], o), z) - lo) > 1e-3:
                continue
            for a, b in zip(e["pts"], e["pts"][1:]):
                t0 = math.atan2(dot(sub(a, o), y), dot(sub(a, o), x))
                t1 = math.atan2(dot(sub(b, o), y), dot(sub(b, o), x))
                d = (t1 - t0 + math.pi) % (2 * math.pi) - math.pi
                arcs.append((t0, d) if d >= 0 else (t0 + d, -d))
    r, out = face["radius"], []
    for t0, d in arcs:
        def p(t, h):
            return add(o, add(mul(z, h), add(mul(x, r * math.cos(t)), mul(y, r * math.sin(t)))))
        a, b, c, e = p(t0, lo), p(t0 + d, lo), p(t0 + d, hi), p(t0, hi)
        quad = [(a, b, c), (a, c, e)]
        out.extend(quad if face["same"] else [(q[0], q[2], q[1]) for q in quad])
    return out
