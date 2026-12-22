"""DXF in and out. Layer convention: ROOMS (closed polylines), ROOM_NAMES, DOORS, WINDOWS."""

import io

import ezdxf
from ezdxf.lldxf.const import DXFError

from .tasks import Door, Solution, Window

APP = "REVIEW"


def to_dxf(sol: Solution) -> str:
    doc = ezdxf.new("R2010")
    doc.units = ezdxf.units.MM
    doc.appids.add(APP)
    msp = doc.modelspace()
    for layer in ("ROOMS", "ROOM_NAMES", "DOORS", "WINDOWS"):
        doc.layers.add(layer)
    for name, x, y, w, d in sol.rooms:
        msp.add_lwpolyline([(x, y), (x + w, y), (x + w, y + d), (x, y + d)], close=True,
                           dxfattribs={"layer": "ROOMS"})
        msp.add_text(name, height=220, dxfattribs={"layer": "ROOM_NAMES"}).set_placement(
            (x + w / 2, y + d / 2))
    for door in sol.doors:
        e = msp.add_circle((door.x, door.y), door.width / 2, dxfattribs={"layer": "DOORS"})
        e.set_xdata(APP, [(1000, door.a), (1000, door.b)])
    for win in sol.windows:
        e = msp.add_circle((win.x, win.y), win.width / 2, dxfattribs={"layer": "WINDOWS"})
        e.set_xdata(APP, [(1000, win.room), (1040, float(win.height))])
    out = io.StringIO()
    doc.write(out)
    return out.getvalue()


def from_dxf(text: str) -> Solution:
    try:
        doc = ezdxf.read(io.StringIO(text))
        msp = doc.modelspace()
        names = [(t.dxf.insert if t.dxf.halign == 0 else t.dxf.align_point, t.dxf.text)
                 for t in msp.query('TEXT[layer=="ROOM_NAMES"]')]
        rooms = []
        for i, pl in enumerate(msp.query('LWPOLYLINE[layer=="ROOMS"]')):
            pts = list(pl.get_points("xy"))
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            x, y, x2, y2 = min(xs), min(ys), max(xs), max(ys)
            label = next((n for p, n in names if x < p[0] < x2 and y < p[1] < y2), f"Room {i + 1}")
            rooms.append((label, round(x), round(y), round(x2 - x), round(y2 - y)))
        doors, windows = [], []
        for c in msp.query('CIRCLE[layer=="DOORS"]'):
            tags = [v for code, v in c.get_xdata(APP) if code == 1000]
            doors.append(Door(tags[0], tags[1], round(c.dxf.center.x), round(c.dxf.center.y),
                              round(c.dxf.radius * 2)))
        for c in msp.query('CIRCLE[layer=="WINDOWS"]'):
            data = c.get_xdata(APP)
            windows.append(Window(data[0][1], round(c.dxf.center.x), round(c.dxf.center.y),
                                  round(c.dxf.radius * 2), round(data[1][1])))
    except (DXFError, ValueError, IndexError, OSError) as exc:
        raise ValueError(f"not a readable review DXF: {exc}") from exc
    if not rooms:
        raise ValueError("no closed polylines on layer ROOMS")
    return Solution(tuple(rooms), tuple(doors), tuple(windows))
