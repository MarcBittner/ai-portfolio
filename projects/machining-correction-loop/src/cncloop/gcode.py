"""Machining intent from a small, stated subset of G-code: drill cycles and full-circle bores."""
import math
import re

SUPPORTED_G = {0, 1, 2, 3, 17, 21, 40, 41, 42, 43, 49, 54, 80, 81, 83, 90, 91, 94}
SUPPORTED_M = {3, 5, 6, 8, 9, 30}

ABSOLUTE = """(BRACKET, ABSOLUTE, CUTTER COMPENSATION)
(T1 D10.0 END MILL)
(T2 D6.6 DRILL)
G21 G17 G90 G40 G54
T1 M06
S6000 M03
G00 X40.0 Y30.0
G43 H01 Z5.0
G01 Z-4.0 F200
G41 D01 X56.0 Y30.0 F400
G03 X56.0 Y30.0 I-16.0 J0.0
G40 G01 X40.0 Y30.0
G01 Z-8.0 F200
G41 D01 X56.0 Y30.0 F400
G03 X56.0 Y30.0 I-16.0 J0.0
G40 G01 X40.0 Y30.0
G00 Z25.0
T2 M06
S3500 M03
G00 X10.0 Y10.0
G43 H02 Z5.0
G81 X10.0 Y10.0 Z-12.0 R2.0 F180
X70.0 Y10.0
X70.0 Y50.0
X10.0 Y50.0
G80
M30
"""

INCREMENTAL = """(SAME PART, ANOTHER PROGRAMMER: INCREMENTAL, TOOL CENTRE PATH)
(T1 D10.0 END MILL)
(T2 D6.6 DRILL)
G21 G17 G90 G40 G54
T1 M06
S6000 M03
G00 X40.0 Y30.0
G43 H01 Z0.0
G91
G01 Z-8.0 F150
X11.0 F400
G03 X0 Y0 I-11.0 J0
G01 X-11.0
G90
G00 Z25.0
T2 M06
S3500 M03
G00 X70.0 Y50.0
G43 H02 Z5.0
G83 X70.0 Y50.0 Z-12.0 R2.0 Q3.0 F180
X10.0
Y10.0
X70.0
G80
M30
"""

PROGRAMS = {"absolute": ABSOLUTE, "incremental": INCREMENTAL}


def read(text):
    tools, features, cut = {}, {}, {}
    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    motion, absolute, comp, tool, cycle = 0, True, False, None, None
    for number, raw in enumerate(text.splitlines(), 1):
        for name, size in re.findall(r"\(T(\d+)\s+D([\d.]+)", raw.upper()):
            tools[int(name)] = float(size)
        line = re.sub(r"\([^)]*\)|;.*", "", raw.upper()).strip()
        if not line or line == "%":
            continue
        words = re.findall(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))", line)
        if re.sub(r"([A-Z])\s*([-+]?(?:\d+\.?\d*|\.\d+))|\s", "", line):
            raise ValueError(f"Line {number}: cannot read '{line[:40]}'.")
        values = {}
        for letter, value in words:
            value = float(value)
            if letter == "G":
                if value not in SUPPORTED_G:
                    raise ValueError(f"Line {number}: G{value:g} is outside the subset this demo reads.")
                if value in (0, 1, 2, 3):
                    motion, cycle = int(value), None
                elif value in (90, 91):
                    absolute = value == 90
                elif value in (40, 41, 42):
                    comp = value != 40
                elif value in (81, 83):
                    cycle = {}
                elif value == 80:
                    cycle = None
            elif letter == "M":
                if value not in SUPPORTED_M:
                    raise ValueError(f"Line {number}: M{value:g} is outside the subset this demo reads.")
            else:
                values[letter] = value
        if "T" in values:
            tool = int(values["T"])
        if not any(k in values for k in "XYZ"):
            continue
        start = dict(pos)
        if cycle is not None:
            for axis in "XY":
                if axis in values:
                    pos[axis] = values[axis] if absolute else pos[axis] + values[axis]
            cycle.update({k: values[k] for k in "ZR" if k in values})
            if "Z" not in cycle:
                raise ValueError(f"Line {number}: drill cycle without a Z depth.")
            size = _diameter(tools, tool, number)
            bottom = cycle["Z"] if absolute else cycle.get("R", 0) + cycle["Z"]
            _keep(features, "Drilled hole", pos["X"], pos["Y"], size, -bottom, tool)
            cut[tool] = cut.get(tool, 0) + abs(bottom)
            continue
        for axis in "XYZ":
            if axis in values:
                pos[axis] = values[axis] if absolute else pos[axis] + values[axis]
        if motion == 0:
            continue
        length = math.dist([start[a] for a in "XYZ"], [pos[a] for a in "XYZ"])
        if motion in (2, 3):
            if math.dist((start["X"], start["Y"]), (pos["X"], pos["Y"])) > 0.001:
                raise ValueError(f"Line {number}: only full circles are read as features.")
            i, j = values.get("I", 0.0), values.get("J", 0.0)
            radius = math.hypot(i, j)
            if radius <= 0:
                raise ValueError(f"Line {number}: arc needs I or J.")
            size = 2 * radius if comp else 2 * radius + _diameter(tools, tool, number)
            _keep(features, "Milled bore", start["X"] + i, start["Y"] + j, size, -pos["Z"], tool)
            length = 2 * math.pi * radius
        if pos["Z"] < 0 and tool is not None:
            cut[tool] = cut.get(tool, 0) + length
    if not features:
        raise ValueError("No drill cycle or full-circle bore found in this program.")
    listed = sorted(features.values(), key=lambda f: (f["kind"] != "Milled bore", f["y_mm"], f["x_mm"]))
    return {"features": listed, "cutting_mm": {f"T{k}": round(v, 1) for k, v in sorted(cut.items())}}


def _diameter(tools, tool, number):
    if tool not in tools:
        raise ValueError(f"Line {number}: no size for tool T{tool}. Add a comment such as (T{tool or 1} D10.0).")
    return tools[tool]


def _keep(features, kind, x, y, size, depth, tool):
    key = (kind, round(x, 3), round(y, 3))
    old = features.get(key)
    features[key] = {
        "kind": kind,
        "x_mm": round(x, 3),
        "y_mm": round(y, 3),
        "diameter_mm": round(size, 3),
        "depth_mm": round(max(depth, old["depth_mm"] if old else depth), 3),
        "tool": f"T{tool}",
    }
