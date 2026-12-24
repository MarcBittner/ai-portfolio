"""Find the routes: decorators and add_api_route on apps and routers, joined through include_router."""

import ast
from collections import Counter
from dataclasses import dataclass, field

from .project import Project
from .values import Func, Lib, Module, Table, Text
from .walk import Depends, Walker

VERBS = {"get", "post", "put", "patch", "delete", "head", "options", "api_route"}
VERSION = {"api", *(f"v{n}" for n in range(10))}


@dataclass
class Route:
    method: str
    path: str
    handler: Func
    dependencies: list
    area: str = ""

    @property
    def name(self) -> str:
        return f"{self.method} {self.path}"


@dataclass
class Found:
    routes: list[Route] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    middleware: list[dict] = field(default_factory=list)


def _dependencies(value) -> list:
    items = value.items if isinstance(value, Table) else []
    return [d.target for d in items if isinstance(d, Depends) and d.target is not None]


def _words(call: ast.Call, walker: Walker, env: dict, module: Module) -> dict:
    return {w.arg: walker.evaluate(w.value, module, env) for w in call.keywords if w.arg}


def _path(value) -> str:
    return value.text if isinstance(value, Text) else ""


def _local_names(fn, walker: Walker, module: Module) -> dict:
    env: dict = {}
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            env[node.targets[0].id] = walker.evaluate(node.value, module, env)
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node is not fn:
            env[node.name] = Func(node, module, f"{fn.name}.{node.name}", closure=env)
        elif isinstance(node, ast.Import | ast.ImportFrom):
            walker._statement(node, env, module)
    return env


def find_routes(project: Project, walker: Walker) -> Found:
    found = Found()
    own: dict[int, list] = {}
    routers: dict[int, Lib] = {}
    parents: dict[int, list] = {}

    def router(value) -> bool:
        if isinstance(value, Lib) and value.ctor in ("fastapi.FastAPI", "fastapi.APIRouter"):
            routers[id(value)] = value
            return True
        return False

    def add(owner: Lib, call: ast.Call, handler, env, module, verb: str, line: int) -> None:
        words = _words(call, walker, env, module)
        path = _path(walker.evaluate(call.args[0], module, env)) if call.args else _path(words.get("path"))
        methods = [verb.upper()]
        if verb in ("api_route", "add_api_route"):
            given = words.get("methods")
            methods = [m.text.upper() for m in given.items if isinstance(m, Text)] if isinstance(given, Table) else []
        if not isinstance(handler, Func):
            found.skipped.append({"file": module.path, "line": line, "why": f"the function behind {path} is not known"})
            return
        for method in methods or ["GET"]:
            own.setdefault(id(owner), []).append((method, path, handler, _dependencies(words.get("dependencies"))))

    def visit(body: list, env: dict, module: Module) -> None:
        for node in body:
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                for decorator in node.decorator_list:
                    call = decorator if isinstance(decorator, ast.Call) else None
                    if call is None or not isinstance(call.func, ast.Attribute):
                        continue
                    verb = call.func.attr
                    if verb not in VERBS | {"websocket", "middleware"}:
                        continue
                    owner = walker.evaluate(call.func.value, module, env)
                    if not router(owner):
                        continue
                    if verb == "middleware":
                        found.middleware.append({"file": module.path, "line": node.lineno, "name": node.name})
                    elif verb == "websocket":
                        found.skipped.append({"file": module.path, "line": node.lineno,
                                              "why": "a websocket route: not read"})
                    else:
                        handler = env.get(node.name) if env else None
                        handler = handler if isinstance(handler, Func) else Func(node, module, node.name)
                        add(owner, call, handler, env, module, verb, node.lineno)
                if any(isinstance(n, ast.Attribute) and n.attr in VERBS | {"include_router", "add_api_route"}
                       for n in ast.walk(node)) and any(
                           isinstance(n, ast.Name) and n.id in ("FastAPI", "APIRouter", "app", "router")
                           for n in ast.walk(node)):
                    visit(node.body, _local_names(node, walker, module), module)
            elif isinstance(node, ast.For):
                over = walker.evaluate(node.iter, module, env)
                if isinstance(over, Table) and isinstance(node.target, ast.Name):
                    for item in over.items:
                        visit(node.body, {**env, node.target.id: item}, module)
                else:
                    visit(node.body, env, module)
            elif isinstance(node, ast.If | ast.With | ast.AsyncWith | ast.Try):
                for part in ("body", "orelse", "finalbody"):
                    visit(getattr(node, part, []), env, module)
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                call = node.value
                if not isinstance(call.func, ast.Attribute):
                    continue
                verb = call.func.attr
                if verb not in ("include_router", "add_api_route", "add_middleware", "mount"):
                    continue
                owner = walker.evaluate(call.func.value, module, env)
                if not router(owner):
                    continue
                if verb == "include_router":
                    child = walker.evaluate(call.args[0], module, env) if call.args else None
                    words = _words(call, walker, env, module)
                    child = child or words.get("router")
                    if router(child):
                        parents.setdefault(id(child), []).append(
                            (id(owner), _path(words.get("prefix")), _dependencies(words.get("dependencies"))))
                    else:
                        found.skipped.append({"file": module.path, "line": node.lineno,
                                              "why": "a router that is not in the files that were sent"})
                elif verb == "add_api_route":
                    handler = walker.evaluate(call.args[1], module, env) if len(call.args) > 1 else None
                    add(owner, call, handler, env, module, verb, node.lineno)
                elif verb == "mount":
                    found.skipped.append({"file": module.path, "line": node.lineno, "why": "a mounted app: not read"})
                else:
                    name = ast.unparse(call.args[0])[:60] if call.args else "?"
                    found.middleware.append({"file": module.path, "line": node.lineno, "name": name})

    for module in list(project.modules.values()):
        visit(module.tree.body, {}, module)

    def places(key: int, seen: tuple = ()) -> list:
        lib = routers[key]
        prefix, deps = _path(lib.kwargs.get("prefix")), _dependencies(lib.kwargs.get("dependencies"))
        if key in seen or not parents.get(key):
            return [(prefix, deps)]
        return [(outer + extra + prefix, [*outer_deps, *more, *deps])
                for owner, extra, more in parents[key] for outer, outer_deps in places(owner, (*seen, key))]

    known = set()
    for key, entries in own.items():
        for prefix, deps in places(key):
            for method, path, handler, extra in entries:
                route = Route(method, prefix + path or "/", handler, [*deps, *extra])
                if route.name not in known:
                    known.add(route.name)
                    found.routes.append(route)
    order = {id(m): i for i, m in enumerate(project.modules.values())}
    found.routes.sort(key=lambda r: (order.get(id(r.handler.module), 0), r.handler.node.lineno))
    _name_areas(found.routes)
    return found


def _name_areas(routes: list[Route]) -> None:
    """An area is the first part of the path that differs, because that is what a load balancer can route by."""
    split = [[p for p in r.path.split("/") if p] for r in routes]
    while split and all(len(s) > 1 and not s[1].startswith("{") for s in split) and (
            len({s[0] for s in split}) == 1 and len(split) > 1 or all(s[0] in VERSION for s in split)):
        split = [s[1:] for s in split]
    for route, parts in zip(routes, split, strict=True):
        while len(parts) > 1 and parts[0] in VERSION:
            parts = parts[1:]
        first = parts[0] if parts else ""
        route.area = first if first and not first.startswith("{") else "root"


def common_prefixes(routes: list[Route]) -> dict[str, list[str]]:
    """For each area the paths a load balancer needs to send it all its requests."""
    result: dict[str, Counter] = {}
    for route in routes:
        parts = [p for p in route.path.split("/") if p]
        end = parts.index(route.area) + 1 if route.area in parts else 0
        result.setdefault(route.area, Counter())["/" + "/".join(parts[:end])] += 1
    return {area: sorted(paths) for area, paths in result.items()}
