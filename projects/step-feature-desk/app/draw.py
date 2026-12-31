"""Two dimensioned views as SVG: from the top and from the front, hidden edges dashed."""
import time

from app import mesh
from app.geom import add, cross, dot, mul, norm, ray, sub, unit

HIDDEN_SECONDS = 1.5


def _silhouettes(faces, tris, towards):
    """The outline lines of cylinders seen from the side, which are not edges of the model."""
    for f in faces:
        if f["kind"] != "cylinder" or not tris[f["id"]] or norm(cross(f["axis"], towards)) < 0.99:
            continue
        o, z = f["origin"], f["axis"]
        points = [p for t in tris[f["id"]] for p in t]
        heights = [dot(sub(p, o), z) for p in points]
        radials = [unit(sub(sub(p, o), mul(z, dot(sub(p, o), z)))) for p in points]
        for side in (unit(cross(z, towards)), unit(cross(towards, z))):
            if any(dot(r, side) > 0.9999 for r in radials):
                base = add(o, mul(side, f["radius"]))
                yield add(base, mul(z, min(heights))), add(base, mul(z, max(heights)))


def _facing(flat, towards):
    """Each triangle with its box as seen along an axis, so that most are ruled out before the exact ray test."""
    across, up = (k for k in range(3) if not towards[k])
    along = next(k for k in range(3) if towards[k])
    out = []
    for t in flat:
        b = mesh.box(t)
        far = max(p[along] * towards[along] for p in t)
        out.append((b[2 * across] - 1e-3, b[2 * across + 1] + 1e-3, b[2 * up] - 1e-3, b[2 * up + 1] + 1e-3, far + 1e-3, t))
    return out


def _views(faces, edges, tris, towards, deadline):
    """Segments of every edge and outline, marked hidden when material lies between it and the viewer."""
    near = _facing([t for group in tris.values() for t in group], towards)
    across, up = (k for k in range(3) if not towards[k])
    along = next(k for k in range(3) if towards[k])
    segments = [pair for uses in edges.values() for pair in zip(uses[0][1]["pts"], uses[0][1]["pts"][1:])]
    out = []
    for a, b in [*segments, *_silhouettes(faces, tris, towards)]:
        mid = add(mul(add(a, b), 0.5), mul(towards, 0.01))
        u, v, w = mid[across], mid[up], mid[along] * towards[along]
        hidden = time.monotonic() < deadline and any(
            a0 <= u <= a1 and b0 <= v <= b1 and far > w and ray(mid, towards, t) is not None for a0, a1, b0, b1, far, t in near)
        out.append((a, b, hidden))
    return out


def svg(faces, edges, tris, low, high, features, pockets):
    size = [high[k] - low[k] for k in range(3)]
    span = max(size[0], 1.0)
    s = 420 / max(span, size[1] + size[2], 1.0)
    text, gap, pad = 12, 46, 40
    w, top_h, front_h = size[0] * s, size[1] * s, size[2] * s
    deadline = time.monotonic() + HIDDEN_SECONDS
    out = []

    def line(x1, y1, x2, y2, cls):
        out.append(f'<line class="{cls}" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}"/>')

    def label(x, y, words, anchor="middle", faces=()):
        attr = f' data-faces="{" ".join(faces)}"' if faces else ""
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{text}"{attr}>{words}</text>')

    for towards, across, up, oy, height in (((0, 0, 1), 0, 1, pad, top_h), ((0, -1, 0), 0, 2, pad + top_h + gap, front_h)):
        drawn = {}
        for a, b, hidden in _views(faces, edges, tris, towards, deadline):
            p = (pad + (a[across] - low[across]) * s, oy + height - (a[up] - low[up]) * s)
            q = (pad + (b[across] - low[across]) * s, oy + height - (b[up] - low[up]) * s)
            if abs(p[0] - q[0]) + abs(p[1] - q[1]) < 0.2:
                continue
            key = tuple(sorted(((round(p[0]), round(p[1])), (round(q[0]), round(q[1])))))
            if key not in drawn or drawn[key][2] and not hidden:
                drawn[key] = (p, q, hidden)
        for p, q, hidden in sorted(drawn.values(), key=lambda v: not v[2]):
            line(*p, *q, "hid" if hidden else "vis")

    y = pad - 12
    line(pad, y, pad + w, y, "dim")
    label(pad + w / 2, y - 5, f"{size[0]:g}")
    for oy, height, value in ((pad, top_h, size[1]), (pad + top_h + gap, front_h, size[2])):
        x = pad + w + 12
        line(x, oy, x, oy + height, "dim")
        label(x + 5, oy + height / 2 + 4, f"{value:g}", "start")
    label(pad, pad + top_h + 16, "TOP", "start")
    y = pad + top_h + gap + front_h + 18
    label(pad, y, "FRONT", "start")

    notes = {}
    for f in features:
        if f["type"] == "hole":
            key = f'\u00d8{f["diameter"]:g} ' + ("THRU" if f["through"] else f'x {f["depth"]:g} DEEP')
            notes.setdefault(key, []).append(f)
    lines = [(f"{len(v)}x {k}", [i for f in v for i in f["faces"]]) for k, v in notes.items()]
    for p in pockets:
        radius = f', R{p["corner_radius"]:g}' if p.get("corner_radius") else ""
        lines.append((f'POCKET {p["length"]:g} x {p["width"]:g} x {p["depth"]:g} DEEP{radius}', p["faces"]))
    lines.append(("mm. General tolerance ISO 2768-1 medium", []))
    for words, faces in lines:
        y += 17
        label(pad, y, words, "start", faces)
    width = max(pad * 2 + w + 20, 340)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {y + 14:.0f}" role="img" '
            f'aria-label="Top and front view with dimensions">{"".join(out)}</svg>')
