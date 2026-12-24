"""MCP tool registry: JSON-schema'd tools over the part store, scope-checked and audited."""

import itertools
import threading

from cad_agent import cad
from cad_agent.auth import TOOL_SCOPE, Principal, allowed
from cad_agent.cad import CadError

MAX_TEXT = 64_000
_NUM = {"type": "number"}
_STR = {"type": "string"}
_MAT = {"type": "string", "enum": sorted(cad.MATERIALS)}

TOOLS: dict[str, dict] = {
    "create_part": {
        "description": "Create a box or cylinder blank (millimetres). Box: length, width, "
                       "thickness. Cylinder: radius, thickness.",
        "properties": {"name": _STR, "shape": {"type": "string", "enum": ["box", "cylinder"]},
                       "length": _NUM, "width": _NUM, "radius": _NUM, "thickness": _NUM,
                       "material": _MAT},
        "required": ["name", "shape", "thickness"]},
    "add_hole": {
        "description": "Drill a through-hole at (x, y) from the part's lower-left corner.",
        "properties": {"part_id": _STR, "x": _NUM, "y": _NUM, "dia": _NUM},
        "required": ["part_id", "x", "y", "dia"]},
    "get_properties": {"description": "Volume, mass and bounding box of a part.",
                       "properties": {"part_id": _STR}, "required": ["part_id"]},
    "check_dfm": {"description": "Manufacturability findings (min wall, drill size, web).",
                  "properties": {"part_id": _STR}, "required": ["part_id"]},
    "quote": {"description": "CNC machining time and price for a quantity.",
              "properties": {"part_id": _STR, "qty": _NUM}, "required": ["part_id"]},
    "render_svg": {"description": "Top-view SVG drawing of the part.",
                   "properties": {"part_id": _STR}, "required": ["part_id"]},
    "list_parts": {"description": "Parts in the workspace.", "properties": {}, "required": []},
    "run_cad_script": {
        "description": "Run a short Python CAD script in the sandbox (queued, resource-limited). "
                       "Assign the finished part to `part`.",
        "properties": {"code": _STR}, "required": ["code"]},
}


class ToolError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


def schema(name: str) -> dict:
    t = TOOLS[name]
    return {"type": "object", "properties": t["properties"], "required": t["required"],
            "additionalProperties": False}


def validate(name: str, args: object) -> str | None:
    if not isinstance(args, dict):
        return "arguments must be an object"
    t = TOOLS[name]
    for k in t["required"]:
        if k not in args:
            return f"missing required argument: {k}"
    for k, v in args.items():
        spec = t["properties"].get(k)
        if spec is None:
            return f"unexpected argument: {k}"
        if spec["type"] == "number" and (isinstance(v, bool) or not isinstance(v, int | float)):
            return f"{k} must be a number"
        if spec["type"] == "string":
            if not isinstance(v, str):
                return f"{k} must be a string"
            if len(v) > MAX_TEXT:
                return f"{k} is over {MAX_TEXT} characters"
            if "enum" in spec and v not in spec["enum"]:
                return f"{k} must be one of {spec['enum']}"
    return None


class Workspace:
    MAX_PARTS = 200

    def __init__(self):
        self.parts: dict[str, cad.Part] = {}
        self.owner: dict[str, str] = {}
        self.ids = itertools.count(1)
        self.lock = threading.Lock()

    def put(self, part: cad.Part, owner: str) -> str:
        with self.lock:
            if len(self.parts) >= self.MAX_PARTS:
                oldest = next(iter(self.parts))
                self.parts.pop(oldest)
                self.owner.pop(oldest, None)
            pid = f"p{next(self.ids)}"
            self.parts[pid] = part
            self.owner[pid] = owner
            return pid

    def get(self, pid: str) -> cad.Part:
        part = self.parts.get(pid)
        if part is None:
            raise ToolError("not-found", f"no part {pid!r}")
        return part


def call(ws: Workspace, principal: Principal, name: str, args: dict) -> dict:
    """Run one non-script tool. Raises ToolError; never trusts ``args`` before validation."""
    if name not in TOOLS:
        raise ToolError("unknown-tool", f"unknown tool {name!r}")
    if not allowed(principal, name):
        raise ToolError("permission", f"{principal.name} lacks the scope for {name}")
    err = validate(name, args)
    if err:
        raise ToolError("bad-arguments", err)
    try:
        return _run(ws, principal, name, args)
    except CadError as exc:
        raise ToolError("cad-error", str(exc)) from exc


def _run(ws: Workspace, principal: Principal, name: str, a: dict) -> dict:
    if name == "create_part":
        mat = a.get("material", "aluminum-6061")
        if a["shape"] == "box":
            if "length" not in a or "width" not in a:
                raise ToolError("bad-arguments", "box needs length and width")
            part = cad.box(a["length"], a["width"], a["thickness"], mat, a["name"])
        else:
            if "radius" not in a:
                raise ToolError("bad-arguments", "cylinder needs radius")
            part = cad.cylinder(a["radius"], a["thickness"], mat, a["name"])
        return {"part_id": ws.put(part, principal.name), **part.properties()}
    if name == "list_parts":
        return {"parts": [{"part_id": k, **p.properties()} for k, p in list(ws.parts.items())][-20:]}
    part = ws.get(a["part_id"])
    if name == "add_hole":
        cad.add_hole(part, a["x"], a["y"], a["dia"])
        return {"part_id": a["part_id"], **part.properties()}
    if name == "get_properties":
        return {"part_id": a["part_id"], **part.properties()}
    if name == "check_dfm":
        findings = cad.dfm_check(part)
        return {"part_id": a["part_id"], "pass": not findings, "findings": findings}
    if name == "quote":
        return {"part_id": a["part_id"], **cad.quote(part, int(a.get("qty", 1)))}
    if name == "render_svg":
        return {"part_id": a["part_id"], "svg": cad.svg(part)}
    raise ToolError("unknown-tool", name)


def scope_for(name: str) -> str:
    return TOOL_SCOPE[name]
