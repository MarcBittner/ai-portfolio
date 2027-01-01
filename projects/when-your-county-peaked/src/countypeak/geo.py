"""County outlines: read the TopoJSON of us-atlas, thin its points, and add the one split since."""
import io
import math
import xml.etree.ElementTree as ET
import zipfile


def decode_arcs(topology):
    (sx, sy), (tx, ty) = topology["transform"]["scale"], topology["transform"]["translate"]
    arcs = []
    for arc in topology["arcs"]:
        x = y = 0
        line = []
        for dx, dy in arc:
            x, y = x + dx, y + dy
            line.append((x * sx + tx, y * sy + ty))
        arcs.append(line)
    return arcs


def simplify(line, tolerance):
    """Douglas-Peucker. Ends stay, so neighbors that share a line still meet."""
    if len(line) < 3:
        return list(line)
    (ax, ay), (bx, by) = line[0], line[-1]
    span = math.hypot(bx - ax, by - ay)

    def off(p):
        if not span:
            return math.hypot(p[0] - ax, p[1] - ay)
        return abs((bx - ax) * (ay - p[1]) - (ax - p[0]) * (by - ay)) / span

    far = max(range(1, len(line) - 1), key=lambda i: off(line[i]))
    if off(line[far]) <= tolerance:
        return [line[0], line[-1]]
    return simplify(line[: far + 1], tolerance)[:-1] + simplify(line[far:], tolerance)


def area(ring):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1])) / 2


def _join(arc_ids, arcs):
    ring = []
    for i in arc_ids:
        part = arcs[i] if i >= 0 else arcs[~i][::-1]
        ring += part[1:] if ring else part
    return ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring


def rings_of(geometry, arcs, plain):
    """Outer rings of a county, largest first. A ring that thinning would flatten keeps every point."""
    polygons = [geometry["arcs"]] if geometry["type"] == "Polygon" else geometry["arcs"]
    rings = []
    for polygon in polygons:
        ring = _join(polygon[0], arcs)
        full = _join(polygon[0], plain)
        if len(ring) < 4 or abs(area(ring)) < 0.5 * abs(area(full)):
            ring = full
        if len(ring) >= 3:
            rings.append(ring)
    rings.sort(key=lambda r: -abs(area(r)))
    # Specks beside a much larger part add points and nothing to see.
    return rings[:1] + [r for r in rings[1:] if abs(area(r)) > 0.6]


def state_lines(geometries, arcs):
    """Each stretch of outline that has a different state on each side."""
    sides = {}
    for g in geometries:
        polygons = [g["arcs"]] if g["type"] == "Polygon" else g["arcs"]
        for polygon in polygons:
            for ring in polygon:
                for i in ring:
                    sides.setdefault(i if i >= 0 else ~i, set()).add(g["id"][:2])
    return [arcs[i] for i, states in sorted(sides.items()) if len(states) > 1]


def _conic(lon, lat, turn, center, parallels, scale, translate):
    """d3.geoConicEqualArea with a rotation, as geoAlbersUsa composes it."""
    y0, y1 = (math.radians(p) for p in parallels)
    n = (math.sin(y0) + math.sin(y1)) / 2
    c = 1 + math.sin(y0) * (2 * n - math.sin(y0))
    r0 = math.sqrt(c) / n

    def raw(x, y):
        r = math.sqrt(c - 2 * n * math.sin(y)) / n
        return r * math.sin(x * n), r0 - r * math.cos(x * n)

    px, py = raw(math.radians((lon + turn + 180) % 360 - 180), math.radians(lat))
    cx, cy = raw(*(math.radians(v) for v in center))
    return translate[0] + scale * (px - cx), translate[1] - scale * (py - cy)


# The two panels of d3.geoAlbersUsa().scale(1300).translate([487.5, 305]) that us-atlas was drawn with.
def lower48(lon, lat):
    return _conic(lon, lat, 96, (-0.6, 38.7), (29.5, 45.5), 1300, (487.5, 305))


def alaska(lon, lat):
    return _conic(lon, lat, 154, (-2, 58.5), (55, 65), 1300 * 0.35, (487.5 - 0.307 * 1300, 305 + 0.201 * 1300))


def read_kml(zip_bytes):
    """{FIPS: {name, state, rings}} from the Census Bureau's zipped 2020 county KML."""
    archive = zipfile.ZipFile(io.BytesIO(zip_bytes))
    root = ET.fromstring(archive.read(next(n for n in archive.namelist() if n.endswith(".kml"))))
    ns = {"k": "http://www.opengis.net/kml/2.2"}
    out = {}
    for mark in root.iter("{http://www.opengis.net/kml/2.2}Placemark"):
        fields = {d.get("name"): d.text for d in mark.iter("{http://www.opengis.net/kml/2.2}SimpleData")}
        rings = []
        for node in mark.findall(".//k:outerBoundaryIs//k:coordinates", ns):
            rings.append([tuple(float(v) for v in pair.split(",")[:2]) for pair in node.text.split()][:-1])
        out[fields["GEOID"]] = {"name": fields["NAMELSAD"], "state": fields["STATE_NAME"], "rings": rings}
    return out
