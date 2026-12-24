"""Reads an agent's tool list and works out which fields of which table each tool can write."""
import json
import re
from dataclasses import dataclass, field

from .conditions import ANY, Row
from .rules import RuleBook

MAX_TOOLS_BYTES = 1_000_000
OPERATIONS = ("read", "insert", "update")
VERBS = {"read": "find get list search read show look fetch query describe",
         "insert": "create insert add open order request submit raise log",
         "update": "update set change resolve close assign reassign approve edit modify cancel reopen"}


class ToolError(ValueError):
    pass


@dataclass
class Tool:
    name: str
    description: str
    schema: dict
    table: str = ""
    operation: str = ""
    lookup: str = ""
    fields: dict = field(default_factory=dict)  # property: field
    fixed: dict = field(default_factory=dict)  # field: value the tool always writes
    guessed: str = ""
    raw: dict = field(default_factory=dict)
    claude: bool = False

    @property
    def properties(self) -> dict:
        return self.schema.get("properties") or {}

    @property
    def required(self) -> list:
        return self.schema.get("required") or []

    def property_for(self, name: str) -> str | None:
        return next((p for p, f in self.fields.items() if f == name), None)

    def always(self, name: str) -> bool:
        return name in self.fixed or self.property_for(name) in self.required

    def never_empty(self, name: str) -> bool:
        if name in self.fixed:
            return self.fixed[name] != ""
        spec = self.properties.get(self.property_for(name), {})
        filled = "" not in spec["enum"] if spec.get("enum") else spec.get("minLength", 0) >= 1 \
            or spec.get("type") in ("integer", "number", "boolean")
        return self.always(name) and filled

    def values(self, name: str):
        if name in self.fixed:
            return frozenset({self.fixed[name]})
        spec = self.properties.get(self.property_for(name), {})
        if "const" in spec:
            return frozenset({as_text(spec["const"])})
        if spec.get("enum"):
            return frozenset(as_text(v) for v in spec["enum"])
        return frozenset({"true", "false"}) if spec.get("type") == "boolean" else ANY

    def writes(self) -> list[str]:
        return [*self.fixed, *(f for f in self.fields.values() if f not in self.fixed)]

    def rows(self) -> tuple[Row, Row | None]:
        """Any record after this tool wrote to it, and before."""
        before = Row(default=ANY)
        sent = {f: self.values(f) if self.always(f) else ANY for f in self.writes()}
        return before.write(sent), before if self.operation == "update" else None


def as_text(value) -> str:
    return "" if value is None else str(value).lower() if isinstance(value, bool) else str(value)


def read_tools(data: bytes, book: RuleBook, bindings: dict | None = None) -> list[Tool]:
    if len(data) > MAX_TOOLS_BYTES:
        raise ToolError("The tool list is larger than 1 MB")
    try:
        found = json.loads(data)
    except (ValueError, RecursionError) as e:
        raise ToolError(f"The tool list is not JSON ({str(e)[:100]})") from e
    if isinstance(found, dict):
        found = found["result"] if isinstance(found.get("result"), dict) else found
        found = found.get("tools", [found] if "name" in found else None)
    if not isinstance(found, list) or not found or len(found) > 200:
        raise ToolError('Expected 1 to 200 tools: {"tools": [...]} from MCP tools/list, or a list of Claude tools')
    tools = []
    for raw in found:
        if not isinstance(raw, dict) or not isinstance(raw.get("name"), str):
            raise ToolError("Every tool needs a name")
        schema = raw.get("inputSchema") or raw.get("input_schema") or {}
        properties = schema.get("properties") if isinstance(schema, dict) else None
        if not isinstance(schema, dict) or not isinstance(properties or {}, dict) \
                or not all(isinstance(p, dict) for p in (properties or {}).values()) \
                or not isinstance(schema.get("required") or [], list):
            raise ToolError(f"The input schema of '{raw['name'][:60]}' is not a JSON schema object")
        tool = Tool(raw["name"], str(raw.get("description") or ""), schema, raw=raw, claude="input_schema" in raw)
        meta = raw.get("_meta") if isinstance(raw.get("_meta"), dict) else {}
        _bind(tool, (bindings or {}).get(tool.name) or meta.get("preflight") or raw.get("preflight"), book)
        tools.append(tool)
    if len({t.name for t in tools}) != len(tools):
        raise ToolError("Two tools have the same name")
    return tools


def _bind(tool: Tool, given, book: RuleBook) -> None:
    if given is None:
        given = _guess(tool, book)
    if not isinstance(given, dict):
        raise ToolError(f"The preflight entry of '{tool.name[:60]}' is not an object")
    fields, fixed = given.get("fields") or {}, given.get("set") or {}
    if not isinstance(fields, dict) or not isinstance(fixed, dict):
        raise ToolError(f"'fields' and 'set' of '{tool.name[:60]}' must be objects")
    tool.table, tool.operation = str(given.get("table") or ""), str(given.get("operation") or "")
    if tool.operation and tool.operation not in OPERATIONS:
        raise ToolError(f"The operation of '{tool.name[:60]}' must be one of {', '.join(OPERATIONS)}")
    tool.lookup = str(given.get("lookup") or "")
    tool.fixed = {str(k): as_text(v) for k, v in fixed.items()}
    tool.fields = {p: str(fields.get(p, p)) for p in tool.properties if p != tool.lookup}


def _guess(tool: Tool, book: RuleBook) -> dict:
    """A tool list says nothing about tables. A guess is shown as a guess and never ends in "ready"."""
    words = re.sub(r"[^a-z0-9]+", " ", f"{tool.name} {tool.description}".lower())
    hints = tool.raw.get("annotations") or {}
    first = words.split()
    operation = "read" if isinstance(hints, dict) and hints.get("readOnlyHint") is True else next(
        (op for w in first for op, verbs in VERBS.items() if w in verbs.split()), "")
    tables = sorted((t for t in book.tables() if re.search(rf"\b{re.escape(t.replace('_', ' '))}s?\b", words)),
                    key=len, reverse=True)
    if operation == "read" and hints:
        return {"operation": "read", "table": tables[0] if tables else ""}
    lookup = next((p for p in ("sys_id", "number", "id") if p in tool.properties), "") if operation != "insert" else ""
    if not tables or not operation:
        tool.guessed = "The tool list does not say which table this tool writes to"
        return {"table": "", "operation": operation, "lookup": lookup}
    tool.guessed = f"Table '{tables[0]}' and operation '{operation}' are guessed from the name and description"
    return {"table": tables[0], "operation": operation, "lookup": lookup}
