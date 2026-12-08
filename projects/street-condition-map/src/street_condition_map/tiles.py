"""Tile pyramid over the city: coarse hex bins at low zoom, individual points at the deepest zoom."""

from collections import Counter

from street_condition_map import data, geo, query


def tile(z: int, x: int, y: int, spec: query.Spec) -> dict:
    x0, y0, x1, y1 = geo.tile_bounds(z, x, y)
    all_rows = query.run(spec)
    rows = [d for d in all_rows if x0 <= d.x < x1 and y0 <= d.y < y1]
    base = {"z": z, "x": x, "y": y, "bounds": [x0, y0, x1, y1]}
    if z >= geo.MAX_ZOOM:
        return base | {"kind": "points", "points": [query.point_json(d) for d in rows]}
    size = geo.HEX_ZOOMS[z]
    cells: dict[tuple[int, int], list[data.Detection]] = {}
    for d in all_rows:
        cells.setdefault(geo.hex_cell(d.x, d.y, size), []).append(d)
    hexes = []
    for cell, members in cells.items():
        cx, cy = geo.hex_center(cell, size)
        if not (x0 <= cx < x1 and y0 <= cy < y1):
            continue
        top = Counter(m.category for m in members).most_common(1)[0][0]
        hexes.append({"q": cell[0], "r": cell[1], "count": len(members), "top_category": top,
                      "cx": round(cx, 1), "cy": round(cy, 1),
                      "corners": [[round(a, 1), round(b, 1)] for a, b in geo.hex_corners(cell, size)]})
    return base | {"kind": "hexes", "size": size, "hexes": hexes}
