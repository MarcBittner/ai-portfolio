"""Reads the datadog_monitor resources of a Terraform file."""
import math
import re
from dataclasses import dataclass, field

import hcl2
from lark.exceptions import LarkError

MAX_FILE = 40_000
MAX_MONITORS = 40
OPTIONS = hcl2.SerializationOptions(strip_string_quotes=True, preserve_heredocs=False, with_meta=True,
                                    explicit_blocks=False, with_comments=False, preserve_scientific_notation=False)
REF = re.compile(r"\$\{([^{}]*)\}")
PAGER = re.compile(r"@(?:pagerduty|opsgenie|oncall|victorops|splunk-on-call)[\w.-]*")
HANDLE = re.compile(r"@[\w.-]+")
BLOCK = re.compile(r"\{\{\s*([#^/])\s*(is_\w+)[^}]*\}\}")


class TerraformError(ValueError):
    pass


class Unresolved(ValueError):
    pass


@dataclass
class Monitor:
    key: str
    name: str
    line: int
    query: str = ""
    message: str = ""
    tags: tuple = ()
    critical: float | None = None
    recovery: float | None = None
    delay: int = 0  # seconds
    full_window: bool = True
    no_data: bool = False
    no_data_minutes: int = 10
    problem: str = ""

    @property
    def service(self) -> str:
        own = [t.split(":", 1)[1] for t in self.tags if t.startswith("service:")]
        scoped = re.findall(r"[{,]\s*service:([\w.-]+)", self.query)
        return (own or scoped or [""])[0]


@dataclass
class File:
    monitors: list[Monitor] = field(default_factory=list)
    resources: list[tuple[str, str]] = field(default_factory=list)


def pager_handles(message: str, event: str) -> list[str]:
    """Handles that ring a pager for this event ("alert" or "no data"), after the {{#is_...}} blocks are applied."""
    return [h for h in handles(message, event) if PAGER.fullmatch(h)]


def handles(message: str, event: str) -> list[str]:
    true = {"alert": {"is_alert"}, "no data": {"is_no_data"}}[event]
    stack, out, pos = [], [], 0
    for m in [*BLOCK.finditer(message), None]:
        text = message[pos:m.start() if m else len(message)]
        if all(stack):
            out += [h for h in HANDLE.findall(text) if h not in out]
        if m:
            pos = m.end()
            if m[1] == "/":
                stack = stack[:-1]
            else:
                stack.append((m[2] in true) == (m[1] == "#"))
    return out


def read(text: str) -> File:
    if len(text) > MAX_FILE:
        raise TerraformError(f"the file is larger than {MAX_FILE // 1000} KB")
    if not text.strip():
        return File()
    try:
        tree = hcl2.loads(text.rstrip() + "\n", serialization_options=OPTIONS)
        scope = _Scope(tree)
    except LarkError as e:
        line = getattr(e, "line", None)
        at = f"line {line}" if isinstance(line, int) and line > 0 else "the end of the file"
        raise TerraformError(f"This is not valid Terraform: check {at}") from None
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        raise TerraformError("This is not valid Terraform") from None
    out = File()
    for kind, name, body in scope.resources:
        if kind != "datadog_monitor":
            out.resources.append((kind, name))
            continue
        if any(m.key == name for m in out.monitors):
            raise TerraformError(f"The monitor {name} is defined twice")
        if len(out.monitors) == MAX_MONITORS:
            raise TerraformError(f"A file may hold {MAX_MONITORS} monitors here. Split it")
        out.monitors.append(_monitor(name, body, scope))
    return out


class _Scope:
    def __init__(self, tree: dict):
        self.locals = {k: v for block in tree.get("locals", []) for k, v in block.items()}
        self.vars = {name: body for block in tree.get("variable", []) for name, body in _named(block)}
        self.resources = [(kind, name, body) for block in tree.get("resource", []) for kind, inner in _named(block)
                          for name, body in _named(inner)]
        self.byname = {(kind, name): body for kind, name, body in self.resources}

    def value(self, v, depth=0):
        if depth > 10:
            raise Unresolved("references that point at each other")
        if isinstance(v, list):
            return [self.value(x, depth + 1) for x in v]
        if not isinstance(v, str):
            return v
        whole = REF.fullmatch(v)
        if whole:
            return self.lookup(whole[1].strip(), depth)
        return REF.sub(lambda m: _text(self.lookup(m[1].strip(), depth)), v)

    def lookup(self, ref: str, depth: int):
        parts = ref.split(".")
        if len(parts) == 2 and parts[0] == "local" and parts[1] in self.locals:
            return self.value(self.locals[parts[1]], depth + 1)
        if len(parts) == 2 and parts[0] == "var" and "default" in self.vars.get(parts[1], {}):
            return self.value(self.vars[parts[1]]["default"], depth + 1)
        if len(parts) == 3 and parts[2] in self.byname.get((parts[0], parts[1]), {}):
            return self.value(self.byname[(parts[0], parts[1])][parts[2]], depth + 1)
        if re.fullmatch(r"-?\d+(\.\d+)?", ref):
            return float(ref)
        raise Unresolved(f"{ref} has no value in this file")


def _named(block: dict):
    return [(k, v) for k, v in block.items() if isinstance(v, dict)]


def _text(v) -> str:
    if isinstance(v, bool):
        return str(v).lower()
    return f"{v:g}" if isinstance(v, float) else str(v)


def _monitor(key: str, body: dict, scope: _Scope) -> Monitor:
    m = Monitor(key, key, body.get("__start_line__") or 1)
    try:
        for word in ("count", "for_each", "dynamic"):
            if word in body:
                raise Unresolved(f"{word} is not supported: write the monitor out")
        m.name = _text(scope.value(body.get("name", key)))
        m.message = _text(scope.value(body.get("message", "")))
        m.tags = tuple(_text(t) for t in _list(scope.value(body.get("tags", []))))
        kind = scope.value(body.get("type", ""))
        m.query = _text(scope.value(body.get("query", "")))
        if kind not in ("metric alert", "query alert"):
            raise Unresolved(f"monitors of the type '{kind}' cannot be replayed from metrics")
        limits = body.get("monitor_thresholds") or [{}]
        if not isinstance(limits, list) or not isinstance(limits[0], dict):
            raise Unresolved("monitor_thresholds must be a block")
        limits = limits[0]
        m.critical = _number(scope.value(limits.get("critical")), "critical")
        m.recovery = _number(scope.value(limits.get("critical_recovery")), "critical_recovery")
        m.delay = int(_number(scope.value(body.get("evaluation_delay", 0)), "evaluation_delay") or 0)
        if not 0 <= m.delay <= 86400:
            raise Unresolved("evaluation_delay must be between 0 and 86400 seconds")
        m.full_window = _bool(scope.value(body.get("require_full_window", True)), "require_full_window")
        m.no_data = _bool(scope.value(body.get("notify_no_data", False)), "notify_no_data")
        m.no_data_minutes = int(_number(scope.value(body.get("no_data_timeframe", 10)), "no_data_timeframe") or 10)
        if m.no_data_minutes < 1:
            raise Unresolved("no_data_timeframe must be at least 1 minute")
    except Unresolved as e:
        m.problem = str(e)
    return m


def _list(v):
    return v if isinstance(v, list) else [v]


def _number(v, name):
    if v is None:
        return None
    try:
        n = float(v)
    except (TypeError, ValueError):
        n = math.nan
    if not math.isfinite(n):
        raise Unresolved(f"{name} must be a number")
    return n


def _bool(v, name):
    if isinstance(v, bool):
        return v
    if v in ("true", "false"):
        return v == "true"
    raise Unresolved(f"{name} must be true or false")
