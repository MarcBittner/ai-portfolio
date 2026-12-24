"""Judge what the walker wrote down, and look at the migrations."""

import ast
from collections import Counter
from dataclasses import asdict, dataclass, field

from . import known
from .project import Project
from .routes import common_prefixes, find_routes
from .values import Text
from .walk import Gap, Site, Step, Walker

RULES = {
    "blocks-loop": "blocks the event loop",
    "holds-connection": "holds a database connection while it waits outside",
    "thread-wait": "keeps a thread of the shared pool waiting",
    "no-time-limit": "has no time limit",
    "shared-host": "two areas depend on one outside address",
    "lock-no-limit": "a migration waits for its lock without a limit",
}


@dataclass
class Finding:
    rule: str
    file: str
    line: int
    callee: str
    message: str
    chain: list[Step]
    routes: list[str]
    area: str
    areas: list[str]
    keys: list[str]
    host: str = ""
    table: str = ""


@dataclass
class RouteInfo:
    method: str
    path: str
    area: str
    file: str
    line: int
    is_async: bool
    uses_thread: bool
    uses_db: bool
    tables: list[str]
    hosts: list[str]
    waits_outside: bool

    @property
    def name(self) -> str:
        return f"{self.method} {self.path}"


@dataclass
class Result:
    routes: list[RouteInfo] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    unfollowed: list[Gap] = field(default_factory=list)
    unreadable: list[dict] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    middleware: list[dict] = field(default_factory=list)
    unjudged: list[str] = field(default_factory=list)
    paths: dict[str, list[str]] = field(default_factory=dict)
    files: int = 0
    followed: int = 0
    library: int = 0

    @property
    def share_followed(self) -> float:
        total = self.followed + len(self.unfollowed)
        return self.followed / total if total else 1.0

    def as_dict(self) -> dict:
        return {**asdict(self), "share_followed": round(self.share_followed, 3)}


def _judge(site: Site) -> list[tuple[str, str]]:
    where = f"`{site.file}:{site.line}`"
    target = site.host.lstrip("$") or "another system"
    found = []
    if site.on_loop and site.blocks:
        what = {"outside": f"waits for {target}", "sleep": "sleeps", "program": "waits for another program",
                "database": "waits for the database"}[site.kind]
        found.append(("blocks-loop", f"{where} {what} inside `async def`. While it waits, this process answers nobody."))
    if site.kind != "outside":
        return found
    if not site.on_loop and not site.hopped:
        message = (f"{where} waits for {target} in a thread. Plain `def` routes and dependencies share one pool of "
                   "threads. When all are waiting, every other one waits too.")
        found.append(("thread-wait", message))
    if site.held and site.held_since:
        since = f"`{site.held_since.file}:{site.held_since.line}`"
        message = (f"{where} waits for {target} and keeps the database connection it took at {since}. When the pool "
                   "is empty, every query in this process waits.")
        found.append(("holds-connection", message))
    if not site.limited:
        found.append(("no-time-limit", f"{where} calls {target} without a time limit. It can wait for ever."))
    return found


def _migrations(project: Project) -> list[tuple[str, int, str, str]]:
    found = []
    for module in project.modules.values():
        path = "/" + module.path
        if not any(part in path for part in ("/migrations/", "/versions/", "/alembic/")):
            continue
        strings = [n.value for n in ast.walk(module.tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        if any("lock_timeout" in s for s in strings):
            continue
        for fn in module.tree.body:
            if not isinstance(fn, ast.FunctionDef) or fn.name != "upgrade":
                continue
            fresh: set[str] = set()
            for node in sorted((n for n in ast.walk(fn) if isinstance(n, ast.Call)), key=lambda n: n.lineno):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                texts = [a.value for a in ast.walk(node) if isinstance(a, ast.Constant) and isinstance(a.value, str)]
                if name == "create_table" and texts:
                    fresh.add(texts[0])
                    continue
                tables = []
                if name in known.ALEMBIC_LOCKS and texts:
                    tables = [texts[1] if name.startswith("create_") and len(texts) > 1 else texts[0]]
                elif name == "create_index" and len(texts) > 1:
                    if not any(k.arg == "postgresql_concurrently" for k in node.keywords):
                        tables = [texts[1]]
                elif name in ("execute", "exec_driver_sql"):
                    tables = [t for s in texts for t in known.LOCKS_TABLE.findall(s)]
                for table in tables:
                    table = table.split(".")[-1]
                    if table not in fresh:
                        found.append((module.path, node.lineno, table, f"op.{name}"))
    return found


def scan(files: dict[str, str]) -> Result:
    project = Project(files)
    walker = Walker(project)
    found = find_routes(project, walker)
    result = Result(files=len(files), unreadable=project.unreadable, skipped=found.skipped,
                    middleware=found.middleware, paths=common_prefixes(found.routes))
    calls: dict = {}
    gaps: dict = {}
    unjudged: set[str] = set()
    grouped: dict[tuple, Finding] = {}
    sites_by_host: dict[str, list] = {}

    def add(rule: str, site_file, line, callee, message, chain, route, host="", table="") -> None:
        key = rule, site_file, line, callee
        finding = grouped.get(key)
        if finding is None:
            finding = grouped[key] = Finding(rule, site_file, line, callee, message, chain, [], route.area, [], [],
                                             host, table)
        if route.name not in finding.routes:
            finding.routes.append(route.name)
        if route.area not in finding.areas:
            finding.areas.append(route.area)
        # No line number: a finding must keep its name when the lines above it change.
        finding.keys.append(f"{rule}|{route.name}|{site_file}|{chain[-1].function if chain else ''}|{callee}")

    for route in found.routes:
        trace = walker.route(route.handler, route.dependencies)
        for key, what in trace.calls.items():
            if calls.get(key) != "followed":
                calls[key] = what
        gaps.update(trace.gaps)
        unjudged |= trace.unjudged
        sites = list(trace.sites.values())
        hosts = sorted({s.host for s in sites if s.kind == "outside" and s.host})
        result.routes.append(RouteInfo(
            route.method, route.path, route.area, route.handler.module.path, route.handler.node.lineno,
            route.handler.is_async, trace.uses_thread, trace.uses_db, sorted(trace.tables), hosts,
            any(s.kind == "outside" for s in sites)))
        for site in sites:
            for rule, message in _judge(site):
                add(rule, site.file, site.line, site.callee, message, site.chain, route, site.host)
            if site.kind == "outside" and site.host:
                sites_by_host.setdefault(site.host, []).append((site, route))

    for host, users in sites_by_host.items():
        areas = sorted({route.area for _, route in users})
        if len(areas) > 1:
            for site, route in users:
                add("shared-host", site.file, site.line, site.callee,
                    f"`{site.file}:{site.line}` calls {host.lstrip('$')} for {' and '.join(areas)}. When that address "
                    "is slow, all of them are, in any layout.", site.chain, route, host)

    for path, line, table, call in _migrations(project):
        users = [r for r in result.routes if table in r.tables]
        by_area = Counter(r.area for r in users)
        area = by_area.most_common(1)[0][0] if by_area else "database"
        message = (f"`{path}:{line}` needs `{table}` for itself. Behind one long query it waits without a limit, and "
                   "every later query on the table waits behind it, in every process.")
        key = "lock-no-limit", path, line, call
        grouped[key] = Finding("lock-no-limit", path, line, call, message, [Step(path, line, "upgrade")],
                               [r.name for r in users], area, sorted(by_area), [f"lock-no-limit|{path}|{table}|{call}"],
                               table=table)

    rank = list(RULES)
    result.findings = sorted(grouped.values(), key=lambda f: (rank.index(f.rule), f.file, f.line))
    result.unfollowed = sorted(gaps.values(), key=lambda g: (g.file, g.line))
    result.unjudged = sorted(unjudged)
    count = Counter(calls.values())
    result.followed, result.library = count["followed"], count["library"]
    return result


__all__ = ["RULES", "Finding", "Result", "RouteInfo", "Text", "scan"]
