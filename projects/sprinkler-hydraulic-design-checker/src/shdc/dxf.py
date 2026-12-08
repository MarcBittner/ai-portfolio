"""ASCII DXF round trip. Layers: PIPE-<size> LINE, HEAD CIRCLE (centre = head), SOURCE POINT, optional FIT-<elbow|tee> POINT."""

from .hydraulics import NetworkError
from .model import SIZES, Network, Node, Pipe


def _entities(text: str):
    lines = [ln.strip() for ln in text.replace("\r", "").split("\n")]
    pairs = [(lines[i], lines[i + 1]) for i in range(0, len(lines) - 1, 2)]
    ents, cur, inside = [], None, False
    for code, val in pairs:
        if code == "0" and val == "SECTION":
            continue
        if code == "2" and val == "ENTITIES":
            inside = True
            continue
        if code == "0" and val == "ENDSEC":
            inside = False
            cur = None
            continue
        if not inside:
            continue
        if code == "0":
            cur = {"type": val}
            ents.append(cur)
        elif cur is not None:
            cur.setdefault(code, val)
    return ents


def _f(e, code, default=0.0) -> float:
    try:
        return float(e.get(code, default))
    except ValueError:
        raise NetworkError(f"bad number in DXF group {code}") from None


def parse(text: str) -> Network:
    ents = _entities(text)
    if not ents:
        raise NetworkError("no entities found: expected an ASCII DXF with an ENTITIES section")
    keys: dict[tuple, str] = {}
    nodes: dict[str, Node] = {}

    def node_at(x, y, z) -> str:
        key = (round(x, 2), round(y, 2), round(z, 2))
        if key not in keys:
            keys[key] = f"N{len(keys) + 1}"
            nodes[keys[key]] = Node(id=keys[key], x=key[0], y=key[1], z=key[2])
        return keys[key]

    pipes, heads, src, fits = [], [], None, []
    for e in ents:
        layer = e.get("8", "").upper()
        t = e["type"]
        if t == "LINE" and layer.startswith("PIPE-"):
            size = layer[5:]
            if size not in SIZES:
                raise NetworkError(f"layer {layer}: size must be one of {', '.join(SIZES)}")
            a = node_at(_f(e, "10"), _f(e, "20"), _f(e, "30"))
            b = node_at(_f(e, "11"), _f(e, "21"), _f(e, "31"))
            if a == b:
                raise NetworkError("zero-length pipe")
            pipes.append((a, b, size))
        elif t == "CIRCLE" and layer.startswith("HEAD"):
            heads.append((_f(e, "10"), _f(e, "20"), _f(e, "30"), layer))
        elif t == "POINT" and layer == "SOURCE":
            src = (_f(e, "10"), _f(e, "20"), _f(e, "30"))
        elif t == "POINT" and layer.startswith("FIT-"):
            fits.append((_f(e, "10"), _f(e, "20"), _f(e, "30"), layer[4:].lower()))
    if src is None:
        raise NetworkError("no SOURCE point: add a POINT on layer SOURCE at the riser")
    if not pipes:
        raise NetworkError("no PIPE-<size> lines found")
    source = node_at(*src)
    for x, y, z, layer in heads:
        nid = node_at(x, y, z)
        k = layer[6:] if layer.startswith("HEAD-K") else ""
        nodes[nid].k = float(k) if k.replace(".", "", 1).isdigit() else 5.6
    out = []
    for i, (a, b, size) in enumerate(pipes, 1):
        out.append(Pipe(id=f"P{i}", a=a, b=b, size=size))
    for x, y, z, kind in fits:
        near = node_at(x, y, z)
        if kind not in ("elbow", "tee"):
            continue
        owner = next((p for p in out if p.b == near), None) or next((p for p in out if p.a == near), None)
        if owner:
            owner.fit.append(kind)
    return Network(source=source, nodes=list(nodes.values()), pipes=out)


def export(net: Network) -> str:
    ids = {n.id: n for n in net.nodes}
    rows = ["0", "SECTION", "2", "ENTITIES"]

    def ent(kind, layer, *coords):
        rows.extend(["0", kind, "8", layer])
        for code, v in coords:
            rows.extend([str(code), f"{v:g}"])

    s = ids[net.source]
    ent("POINT", "SOURCE", (10, s.x), (20, s.y), (30, s.z))
    for p in net.pipes:
        a, b = ids[p.a], ids[p.b]
        ent("LINE", f"PIPE-{p.size}", (10, a.x), (20, a.y), (30, a.z), (11, b.x), (21, b.y), (31, b.z))
        for f in p.fit:
            ent("POINT", f"FIT-{f.upper()}", (10, b.x), (20, b.y), (30, b.z))
    for n in net.nodes:
        if n.k is not None:
            ent("CIRCLE", f"HEAD-K{n.k:g}", (10, n.x), (20, n.y), (30, n.z), (40, 0.5))
    rows.extend(["0", "ENDSEC", "0", "EOF"])
    return "\n".join(rows) + "\n"
