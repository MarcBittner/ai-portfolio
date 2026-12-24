"""Follow one route through the code in the order the statements run.

The walker keeps three things in mind: whether it is on the event loop or in a thread, which database
sessions hold a connection right now, and whether a time limit surrounds the current line. It writes down
every call that waits for something ("site"). Judging the sites is the work of report.py.
"""

import ast
import builtins
import sys
from contextlib import contextmanager
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from . import known
from .project import Project
from .values import (
    Class,
    Const,
    DbSession,
    Ext,
    Func,
    Instance,
    Lib,
    LibMethod,
    Module,
    ModuleValue,
    Partial,
    Stop,
    Table,
    Text,
    Unknown,
)

BUDGET = 60_000
MAX_DEPTH = 40
LIMIT_BLOCKS = {"asyncio.timeout", "asyncio.timeout_at", "anyio.fail_after", "anyio.move_on_after",
                "async_timeout.timeout"}
CONTEXT_MAKERS = {"contextlib.contextmanager", "contextlib.asynccontextmanager"}
# `x.get()` on an unknown object is taken for a dict or a string, although a project class may have a `get` too.
PLAIN_METHODS = {name for kind in (dict, list, set, str, bytes) for name in dir(kind)}
DEPENDS = {"fastapi.Depends", "fastapi.Security", "fastapi.params.Depends"}


@dataclass
class Depends:
    target: object


@dataclass(frozen=True)
class Step:
    file: str
    line: int
    function: str


@dataclass
class Site:
    kind: str  # outside, sleep, program, database
    callee: str
    file: str
    line: int
    chain: list[Step]
    on_loop: bool
    blocks: bool
    hopped: bool
    held: bool = False
    held_since: Step | None = None
    limited: bool = True
    host: str = ""


@dataclass
class Gap:
    file: str
    line: int
    call: str
    why: str


@dataclass
class Trace:
    sites: dict = field(default_factory=dict)
    calls: dict = field(default_factory=dict)
    gaps: dict = field(default_factory=dict)
    tables: set = field(default_factory=set)
    unjudged: set = field(default_factory=set)
    uses_thread: bool = False
    uses_db: bool = False


class Walker:
    def __init__(self, project: Project):
        self.project = project
        self.trace: Trace | None = None
        self.steps = 0
        self._fresh()

    def _fresh(self) -> None:
        self.on_loop = True
        self.hopped = False
        self.limited = False
        self.held: dict[int, Step] = {}
        self.stack: list[tuple[Func, int]] = []
        self.returns: list = []
        self.on_yield = None
        self.memo: dict = {}
        self.loops = 0

    # --- entry points -------------------------------------------------------------------------

    def evaluate(self, expr: ast.expr, module: Module, env: dict | None = None):
        """The value of an expression, without writing anything down."""
        kept = self.__dict__.copy()
        self._fresh()
        self.trace = None
        try:
            return self.ev(expr, env if env is not None else {}, module)
        finally:
            steps = self.steps
            self.__dict__.update(kept)
            self.steps = steps

    def route(self, handler: Func, dependencies: list) -> Trace:
        self._fresh()
        self.steps = 0
        self.trace = trace = Trace()
        solved: dict = {}
        try:
            self._solve_all(dependencies, 0, solved, lambda: self._handler(handler, solved))
        except (Stop, RecursionError) as error:
            reason = error.reason if isinstance(error, Stop) else "the calls are nested too deeply"
            node = handler.node
            trace.gaps[(handler.module.path, node.lineno, 0)] = Gap(
                handler.module.path, node.lineno, handler.qualname, reason)
        return trace

    def _handler(self, handler: Func, solved: dict) -> None:
        def run(env):
            self.on_loop = handler.is_async
            if not handler.is_async and self.trace:
                self.trace.uses_thread = True
            self.call(handler, [], env, handler.node, handler.module)
        self._solve_params(handler, solved, run)

    # --- dependencies: each one runs up to its yield, then the rest of the request runs inside it ---

    def _solve_all(self, wanted: list, index: int, solved: dict, then) -> None:
        if index == len(wanted):
            return then()
        self._solve(wanted[index], solved, lambda _: self._solve_all(wanted, index + 1, solved, then))

    def _solve_params(self, fn: Func, solved: dict, then) -> None:
        found = []
        arguments = fn.node.args
        plain = [*arguments.posonlyargs, *arguments.args]
        defaults = [None] * (len(plain) - len(arguments.defaults)) + list(arguments.defaults)
        pairs = [*zip(plain, defaults, strict=True), *zip(arguments.kwonlyargs, arguments.kw_defaults, strict=True)]
        for arg, default in pairs:
            dep = self.evaluate(default, fn.module) if default is not None else None
            if not isinstance(dep, Depends):
                dep = self._annotated_dependency(arg.annotation, fn.module)
            elif dep.target is None and arg.annotation is not None:
                dep = Depends(self.evaluate(arg.annotation, fn.module))
            if isinstance(dep, Depends):
                found.append((arg.arg, dep.target))
        env: dict = {}

        def step(index):
            if index == len(found):
                return then(env)
            name, target = found[index]

            def got(value):
                env[name] = value
                step(index + 1)
            self._solve(target, solved, got)
        step(0)

    def _solve(self, target, solved: dict, then) -> None:
        key = id(target.node) if isinstance(target, Func | Class) else id(target)
        if key in solved:
            return then(solved[key])

        def ready(value):
            solved[key] = value
            then(value)
        fn = target
        if isinstance(target, Class):
            fn = self._method(target, "__init__") or target
        elif isinstance(target, Instance):
            fn = self._method(target.cls, "__call__", target) or target
        if not isinstance(fn, Func):
            if isinstance(target, Unknown):
                self._gap(getattr(target, "node", None), None, "Depends(...)", target.why or "not a known function")
            return ready(self._instance(target) if isinstance(target, Class) else Unknown())

        def run(env):
            before = self._save()
            self.on_loop, self.hopped = fn.is_async, False
            if not fn.is_async and self.trace:
                self.trace.uses_thread = True
            if not self._is_generator(fn):
                value = self.call(fn, [], env, fn.node, fn.module)
                self._restore(before)
                return ready(Instance(target, [], env) if isinstance(target, Class) else value)
            reached = []

            def inside(value):
                inner = self._save()
                self._restore(before)
                reached.append(1)
                ready(value)
                self._restore(inner)
            self.call(fn, [], env, fn.node, fn.module, on_yield=inside)
            self._restore(before)
            if not reached:
                ready(Unknown())
        self._solve_params(fn, solved, run)

    def _save(self):
        return self.on_loop, self.hopped, self.limited, self.stack, self.returns, self.on_yield, self.loops

    def _restore(self, saved) -> None:
        self.on_loop, self.hopped, self.limited, self.stack, self.returns, self.on_yield, self.loops = saved

    @staticmethod
    def _is_generator(fn: Func) -> bool:
        todo = list(fn.node.body)
        while todo:
            node = todo.pop()
            if isinstance(node, ast.Yield | ast.YieldFrom):
                return True
            if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda | ast.ClassDef):
                todo.extend(ast.iter_child_nodes(node))
        return False

    # --- annotations --------------------------------------------------------------------------

    def _definition(self, expr, module: Module):
        """Follow a type alias to the expression it was given."""
        for _ in range(10):
            if not isinstance(expr, ast.Name):
                break
            entry = module.names.get(expr.id)
            if isinstance(entry, tuple):
                target = self.project.import_target(module, *entry)
                if not isinstance(target, tuple):
                    break
                module, entry = target[0], target[0].names.get(target[1])
            if not isinstance(entry, ast.Assign | ast.AnnAssign):
                break
            expr = entry.value
        return expr, module

    def _annotated(self, annotation, module: Module):
        expr, module = self._definition(annotation, module)
        if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
            try:
                expr = ast.parse(expr.value, mode="eval").body
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                return None, [], module
        if isinstance(expr, ast.Subscript) and isinstance(expr.slice, ast.Tuple):
            base = self.evaluate(expr.value, module)
            if isinstance(base, Ext) and base.name.endswith(".Annotated"):
                return expr.slice.elts[0], expr.slice.elts[1:], module
        return expr, [], module

    def _annotated_dependency(self, annotation, module: Module):
        if annotation is None:
            return None
        kind, extras, module = self._annotated(annotation, module)
        for extra in extras:
            value = self.evaluate(extra, module)
            if isinstance(value, Depends):
                return Depends(self.evaluate(kind, module)) if value.target is None else value
        return None

    def _from_annotation(self, annotation, module: Module):
        if annotation is None:
            return Unknown()
        kind, _, module = self._annotated(annotation, module)
        if kind is None:
            return Unknown()
        value = self.evaluate(kind, module)
        if isinstance(value, Class):
            return self._instance(value)
        if isinstance(value, Ext):
            if value.name in known.SESSION_TYPES:
                return DbSession(known.SESSION_TYPES[value.name])
            if value.name in known.CLIENTS or value.name.endswith(".BackgroundTasks"):
                return Lib(value.name, kwargs={"timeout": Unknown()})
        return Unknown()

    # --- statements ---------------------------------------------------------------------------

    def block(self, body: list, env: dict, module: Module) -> bool:
        """Walk statements in order. True when the block always leaves the function or the loop."""
        for node in body:
            self._tick()
            if isinstance(node, ast.With | ast.AsyncWith):
                if self._with(node, 0, env, module):
                    return True
            elif self._statement(node, env, module):
                return True
        return False

    def _statement(self, node, env: dict, module: Module) -> bool:
        match node:
            case ast.Return():
                self.returns.append(self.ev(node.value, env, module) if node.value else Const(None))
                return True
            case ast.Raise():
                for part in (node.exc, node.cause):
                    if part:
                        self.ev(part, env, module)
                return True
            case ast.Continue() | ast.Break():
                return True
            case ast.FunctionDef() | ast.AsyncFunctionDef():
                outer = self.stack[-1][0].qualname + "." if self.stack else ""
                env[node.name] = Func(node, module, outer + node.name, closure=env)
            case ast.ClassDef():
                env[node.name] = Class(node, module)
            case ast.Assign():
                value = self.ev(node.value, env, module)
                for target in node.targets:
                    self._assign(target, value, env, module)
            case ast.AnnAssign():
                value = self.ev(node.value, env, module) if node.value else Unknown()
                if isinstance(value, Unknown) and not value.strong:
                    value = self._from_annotation(node.annotation, module)
                self._assign(node.target, value, env, module)
            case ast.If():
                self.ev(node.test, env, module)
                return self._branches([node.body, node.orelse], env, module)
            case ast.For() | ast.AsyncFor() | ast.While():
                over = self.ev(node.iter if not isinstance(node, ast.While) else node.test, env, module)
                if not isinstance(node, ast.While):
                    item = over.items[0] if isinstance(over, Table) and over.items else Unknown()
                    self._assign(node.target, item, env, module)
                before = dict(self.held)
                self.loops += 1
                # Twice, because what the first round leaves open is open during the second.
                for _ in range(2 if self.loops == 1 else 1):
                    self.block(node.body, env, module)
                self.loops -= 1
                self.held = {**before, **self.held}
                return self.block(node.orelse, env, module)
            case ast.Try() | ast.TryStar():
                before = dict(self.held)
                ended = self.block(node.body, env, module)
                after = dict(self.held)
                if not ended:
                    ended = self.block(node.orelse, env, module)
                    after = dict(self.held)
                left = [] if ended else [after]
                for handler in node.handlers:
                    self.held = {**before, **after}
                    if handler.name:
                        env[handler.name] = Unknown()
                    if not self.block(handler.body, env, module):
                        left.append(dict(self.held))
                self.held = {k: v for held in left or [after] for k, v in held.items()}
                return self.block(node.finalbody, env, module) or not left
            case ast.Match():
                self.ev(node.subject, env, module)
                return self._branches([*(case.body for case in node.cases), []], env, module)
            case ast.Import() | ast.ImportFrom():
                for alias in node.names:
                    target = self.project.import_target(module, node, alias)
                    if isinstance(target, tuple):
                        target = self.project.lookup(target[0], target[1], self.evaluate) or Unknown()
                    env[alias.asname or alias.name.split(".")[0]] = target
            case ast.Expr() | ast.AugAssign() | ast.Assert() | ast.Delete():
                for child in ast.iter_child_nodes(node):
                    if isinstance(child, ast.expr):
                        self.ev(child, env, module)
        return False

    def _branches(self, bodies: list, env: dict, module: Module) -> bool:
        before, left = dict(self.held), []
        for body in bodies:
            self.held = dict(before)
            if not self.block(body, env, module):
                left.append(self.held)
        self.held = {k: v for held in left for k, v in held.items()} if left else before
        return not left

    def _with(self, node, index: int, env: dict, module: Module) -> bool:
        if index == len(node.items):
            return self.block(node.body, env, module)
        item = node.items[index]
        manager = item.context_expr
        if isinstance(manager, ast.Call):
            fn = self.evaluate(manager.func, module, env)
            if isinstance(fn, Func) and self._makes_context(fn):
                ended = []

                def inside(value):
                    if item.optional_vars:
                        self._assign(item.optional_vars, value, env, module)
                    inner, self.on_yield, self.returns = (self.on_yield, self.returns), outer[0], outer[1]
                    ended.append(self._with(node, index + 1, env, module))
                    self.on_yield, self.returns = inner
                outer = self.on_yield, self.returns
                args, kwargs = self._arguments(manager, env, module)
                self.call(fn, args, kwargs, manager, module, on_yield=inside)
                return bool(ended and ended[0])
        value = self.ev(manager, env, module)
        limited = self.limited
        session = value
        if isinstance(value, LibMethod) and isinstance(value.owner, DbSession):
            session = value.owner
        if isinstance(value, LibMethod) and value.name == "limit":
            self.limited = True
        if isinstance(value, Instance):
            enter = self._method(value.cls, "__enter__", value) or self._method(value.cls, "__aenter__", value)
            if enter:
                value = self.call(enter, [], {}, manager, module)
        if item.optional_vars:
            self._assign(item.optional_vars, session if isinstance(session, DbSession) else value, env, module)
        ended = self._with(node, index + 1, env, module)
        self.limited = limited
        if isinstance(session, DbSession):
            self.held.pop(id(session), None)
        return ended

    def _makes_context(self, fn: Func) -> bool:
        return any(isinstance(v := self.evaluate(d, fn.module), Ext) and v.name in CONTEXT_MAKERS
                   for d in fn.node.decorator_list)

    def _assign(self, target, value, env: dict, module: Module) -> None:
        if isinstance(target, ast.Name):
            env[target.id] = value
        elif isinstance(target, ast.Tuple | ast.List):
            items = value.items if isinstance(value, Table) and len(value.items) == len(target.elts) else None
            for i, part in enumerate(target.elts):
                self._assign(part, items[i] if items else Unknown(), env, module)
        elif isinstance(target, ast.Attribute):
            owner = self.ev(target.value, env, module)
            if isinstance(owner, Instance):
                owner.attrs[target.attr] = value
        elif isinstance(target, ast.Starred):
            self._assign(target.value, Unknown(), env, module)

    # --- expressions --------------------------------------------------------------------------

    def _tick(self) -> None:
        self.steps += 1
        if self.steps > BUDGET and self.trace is not None:
            raise Stop("too many calls to follow from this route")
        if self.steps > 40 * BUDGET:
            raise Stop("too much code to follow")

    def ev(self, node, env: dict, module: Module):
        self._tick()
        match node:
            case ast.Constant():
                return Text(node.value) if isinstance(node.value, str) else Const(node.value)
            case ast.Name():
                return self._name(node.id, env, module)
            case ast.Attribute():
                return self._attribute(self.ev(node.value, env, module), node.attr)
            case ast.Await():
                return self.ev(node.value, env, module)
            case ast.Call():
                return self._call_node(node, env, module)
            case ast.JoinedStr():
                parts = [self.ev(v, env, module) for v in node.values]
                return self._join(parts)
            case ast.FormattedValue():
                return self.ev(node.value, env, module)
            case ast.BinOp():
                parts = [self.ev(node.left, env, module), self.ev(node.right, env, module)]
                return self._join(parts) if isinstance(node.op, ast.Add) else Unknown()
            case ast.IfExp():
                self.ev(node.test, env, module)
                return self._first(self.ev(node.body, env, module), self.ev(node.orelse, env, module))
            case ast.BoolOp():
                return self._first(*[self.ev(v, env, module) for v in node.values])
            case ast.List() | ast.Tuple() | ast.Set():
                return Table([self.ev(v, env, module) for v in node.elts])
            case ast.Dict():
                for key in node.keys:
                    if key is not None:
                        self.ev(key, env, module)
                return Table([self.ev(v, env, module) for v in node.values])
            case ast.Subscript():
                return self._subscript(node, env, module)
            case ast.Lambda():
                return Func(node, module, "lambda", closure=env)
            case ast.NamedExpr():
                value = self.ev(node.value, env, module)
                self._assign(node.target, value, env, module)
                return value
            case ast.Yield():
                value = self.ev(node.value, env, module) if node.value else Const(None)
                if self.on_yield:
                    then, self.on_yield = self.on_yield, None
                    then(value)
                return Unknown()
            case ast.ListComp() | ast.SetComp() | ast.GeneratorExp() | ast.DictComp():
                inner = dict(env)
                for part in node.generators:
                    over = self.ev(part.iter, inner, module)
                    item = over.items[0] if isinstance(over, Table) and over.items else Unknown()
                    self._assign(part.target, item, inner, module)
                    for test in part.ifs:
                        self.ev(test, inner, module)
                for part in [node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]:
                    self.ev(part, inner, module)
                return Unknown()
            case None:
                return Const(None)
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):
                self.ev(child, env, module)
        return Unknown()

    @staticmethod
    def _first(*values):
        for value in values:
            if not isinstance(value, Unknown) and value != Const(None):
                return value
        return values[0]

    @staticmethod
    def _join(parts: list):
        if not parts or not isinstance(parts[0], Text):
            return Unknown()
        text = ""
        for part in parts:
            if not isinstance(part, Text) or (part.host and not part.text):
                break
            text += part.text
        return Text(text, parts[0].host)

    def _name(self, name: str, env: dict, module: Module):
        if name in env:
            value = env[name]
        else:
            value = self.project.lookup(module, name, self.evaluate)
            if value is None:
                if hasattr(builtins, name):
                    return Ext(f"builtins.{name}")
                return Unknown(f"{name} is not defined in the files that were sent", strong=True)
        self._note_table(value)
        return value

    def _note_table(self, value) -> None:
        if self.trace is None or not isinstance(value, Class):
            return
        for node in value.node.body:
            if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
                    and any(getattr(t, "id", "") == "__tablename__" for t in node.targets)):
                self.trace.tables.add(str(node.value.value))

    def _attribute(self, owner, attr: str):
        match owner:
            case ModuleValue():
                found = self.project.lookup(owner.module, attr, self.evaluate)
                if found is not None:
                    self._note_table(found)
                    return found
                child = self.project.modules.get(f"{owner.module.name}.{attr}")
                if child:
                    return ModuleValue(child)
                return Unknown(f"{attr} is not in {owner.module.path}", strong=True)
            case Ext():
                return Ext(f"{owner.name}.{attr}")
            case Class():
                return self._method(owner, attr) or self._class_value(owner, attr) or Unknown()
            case Instance():
                method = self._method(owner.cls, attr, owner)
                if method:
                    if any(isinstance(d, ast.Name) and d.id in ("property", "cached_property")
                           for d in method.node.decorator_list):
                        return self.call(method, [], {}, method.node, method.module)
                    return method
                self._fill(owner)
                if attr in owner.attrs:
                    return owner.attrs[attr]
                return self._class_value(owner.cls, attr) or Unknown()
            case LibMethod():
                return LibMethod(owner.owner, f"{owner.name}.{attr}")
            case Lib() | DbSession() | Func() | Partial():
                return LibMethod(owner, attr)
            case Unknown(strong=True):
                return owner
            case Unknown() if attr == "run_in_executor":
                return LibMethod(owner, attr)
        return Unknown(attr)

    def _bases(self, cls: Class, seen: int = 0):
        yield cls
        if seen < 8:
            for base in cls.node.bases:
                value = self.evaluate(base, cls.module)
                if isinstance(value, Class):
                    yield from self._bases(value, seen + 1)

    def _method(self, cls: Class, name: str, bound=None) -> Func | None:
        for owner in self._bases(cls):
            for node in owner.node.body:
                if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and node.name == name:
                    static = any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in node.decorator_list)
                    return Func(node, owner.module, f"{owner.node.name}.{name}",
                                bound=None if static else bound or Unknown())
        return None

    def _class_value(self, cls: Class, name: str):
        for owner in self._bases(cls):
            for node in owner.node.body:
                if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == name for t in node.targets):
                    return self.evaluate(node.value, owner.module)
                if isinstance(node, ast.AnnAssign) and getattr(node.target, "id", "") == name:
                    if node.value is None:
                        return Text("", f"${name}")
                    value = self.evaluate(node.value, owner.module)
                    return value if isinstance(value, Text) else Unknown()
        return None

    def _instance(self, cls: Class, args=(), kwargs=None) -> Instance:
        return Instance(cls, list(args), dict(kwargs or {}))

    def _fill(self, instance: Instance) -> None:
        """What __init__ puts on the object, read when somebody first asks."""
        if instance.ready:
            return
        instance.ready = True
        init = self._method(instance.cls, "__init__", instance)
        if init:
            kept, self.trace = self.trace, None
            held = dict(self.held)
            try:
                self.call(init, instance.args, instance.kwargs, init.node, init.module)
            finally:
                self.trace, self.held = kept, held

    def _subscript(self, node: ast.Subscript, env: dict, module: Module):
        owner = self.ev(node.value, env, module)
        key = self.ev(node.slice, env, module)
        if isinstance(owner, Ext) and owner.name == "os.environ" and isinstance(key, Text):
            return Text("", f"${key.text}")
        if isinstance(owner, Table):
            if isinstance(key, Const) and isinstance(key.value, int) and -len(owner.items) <= key.value < len(
                    owner.items) and not isinstance(node.value, ast.Dict):
                return owner.items[key.value]
            if any(isinstance(i, Func | Class | Ext | Partial | LibMethod | Instance) for i in owner.items):
                return Unknown("the function is picked from a table while the program runs", strong=True)
        if isinstance(owner, dict) and isinstance(key, Text) and key.text in owner:
            return owner[key.text]
        return owner if isinstance(owner, Unknown) and owner.strong else Unknown()

    # --- calls --------------------------------------------------------------------------------

    def _arguments(self, node: ast.Call, env: dict, module: Module) -> tuple[list, dict]:
        args: list = []
        kwargs: dict = {}
        for arg in node.args:
            if isinstance(arg, ast.Starred):
                value = self.ev(arg.value, env, module)
                args.extend(value.items if isinstance(value, Table) else [])
            else:
                args.append(self.ev(arg, env, module))
        for word in node.keywords:
            value = self.ev(word.value, env, module)
            if word.arg:
                kwargs[word.arg] = value
            elif isinstance(value, dict):
                kwargs.update(value)
        return args, kwargs

    def _call_node(self, node: ast.Call, env: dict, module: Module):
        fn = self.ev(node.func, env, module)
        limited = self.limited
        if isinstance(fn, Ext) and fn.name == "asyncio.wait_for" and (len(node.args) > 1 or node.keywords):
            given = [*node.args[1:2], *(k.value for k in node.keywords if k.arg == "timeout")]
            if not (given and isinstance(given[0], ast.Constant) and given[0].value is None):
                self.limited = True
        if self._streams_in_thread(fn, node, env, module):
            with self._in_thread(hopped=False):
                args, kwargs = self._arguments(node, env, module)
        else:
            args, kwargs = self._arguments(node, env, module)
        self.limited = limited
        return self.call(fn, args, kwargs, node, module)

    def _streams_in_thread(self, fn, node: ast.Call, env: dict, module: Module) -> bool:
        """Starlette reads a plain generator in the thread pool, an async one on the event loop."""
        if not (isinstance(fn, Ext) and fn.name.endswith(".StreamingResponse")):
            return False
        body = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg == "content"), None)
        made_by = self.evaluate(body.func, module, env) if isinstance(body, ast.Call) else None
        return isinstance(made_by, Func) and not isinstance(made_by.node, ast.Lambda) \
            and not made_by.is_async and self._is_generator(made_by)

    def call(self, fn, args: list, kwargs: dict, node, module: Module, on_yield=None):
        match fn:
            case Func():
                return self._call_function(fn, args, kwargs, node, module, on_yield)
            case Class():
                instance = self._instance(fn, args, kwargs)
                init = self._method(fn, "__init__", instance)
                if init:
                    instance.ready = True
                    self._call_function(init, args, kwargs, node, module)
                else:
                    self._count(node, module, "library")
                return instance
            case Instance():
                method = self._method(fn.cls, "__call__", fn)
                return self._call_function(method, args, kwargs, node, module) if method else Unknown()
            case Partial():
                return self.call(fn.fn, [*fn.args, *args], {**fn.kwargs, **kwargs}, node, module)
            case Ext():
                return self._call_library(fn.name, args, kwargs, node, module)
            case Lib() if fn.ctor in known.SESSION_MAKERS:
                self._count(node, module, "library")
                return DbSession(known.SESSION_MAKERS[fn.ctor])
            case LibMethod():
                return self._call_method(fn, args, kwargs, node, module)
            case Unknown(strong=True):
                self._gap(node, module, None, fn.why)
                return fn
            case Unknown() if fn.why in self.project.method_names and fn.why not in PLAIN_METHODS:
                self._gap(node, module, None, "the type of the object is not known here")
                return Unknown()
            case Unknown() if isinstance(getattr(node, "func", None), ast.Name):
                self._gap(node, module, None, "the function is handed in from outside")
                return Unknown()
        self._count(node, module, "library")
        return Unknown()

    def _call_function(self, fn: Func, args: list, kwargs: dict, node, module: Module, on_yield=None):
        self._count(node, module, "followed")
        if not fn.raw and not isinstance(fn.node, ast.Lambda):
            wrapped = self._decorated(fn)
            if wrapped is not None:
                return self.call(wrapped, args, kwargs, node, module, on_yield)
        if sum(f.node is fn.node for f, _ in self.stack) > 1:
            return Unknown()
        if len(self.stack) > MAX_DEPTH:
            raise Stop("the calls are nested too deeply")
        key = None
        if on_yield is None and not any(isinstance(v, Func | Partial | DbSession | Instance | Lib | dict)
                                        for v in [*args, *kwargs.values(), fn.bound]) and fn.closure is None:
            key = id(fn.node), self.on_loop, self.hopped, self.limited, tuple(sorted(self.held))
            if key in self.memo:
                return self.memo[key]
        env = self._bind(fn, args, kwargs)
        held = dict(self.held)
        saved = self._save()
        self.stack = [*self.stack, (fn, getattr(node, "lineno", 0))]
        self.returns, self.on_yield, self.loops = [], on_yield, 0
        if isinstance(fn.node, ast.Lambda):
            self.returns.append(self.ev(fn.node.body, env, fn.module))
        else:
            self.block(fn.node.body, env, fn.module)
        result = next((r for r in self.returns if not isinstance(r, Unknown) and r != Const(None)),
                      self.returns[0] if self.returns else Const(None))
        if isinstance(result, Unknown) and not isinstance(fn.node, ast.Lambda) and fn.node.returns is not None:
            typed = self._from_annotation(fn.node.returns, fn.module)
            result = result if isinstance(typed, Unknown) else typed
        self._restore(saved)
        if key and held == self.held:
            self.memo[key] = result
        return result

    def _decorated(self, fn: Func):
        """The function that really runs when project decorators wrap this one."""
        if not fn.node.decorator_list:
            return None
        value, changed = Func(fn.node, fn.module, fn.qualname, fn.bound, fn.closure, raw=True), False
        for decorator in reversed(fn.node.decorator_list):
            wrap = self.evaluate(decorator, fn.module, dict(fn.closure or {}))
            if isinstance(wrap, Func):
                kept, self.trace = self.trace, None
                held = dict(self.held)
                try:
                    result = self.call(wrap, [value], {}, decorator, fn.module)
                finally:
                    self.trace, self.held = kept, held
                if isinstance(result, Func | Partial):
                    value, changed = result, True
        return value if changed else None

    def _bind(self, fn: Func, args: list, kwargs: dict) -> dict:
        env = dict(fn.closure or {})
        spec = fn.node.args
        names = [*spec.posonlyargs, *spec.args]
        args = [fn.bound, *args] if fn.bound is not None else list(args)
        kwargs = dict(kwargs)
        defaults = dict(zip([a.arg for a in names][::-1], spec.defaults[::-1], strict=False))
        defaults.update({a.arg: d for a, d in zip(spec.kwonlyargs, spec.kw_defaults, strict=True) if d})
        for arg in [*names, *spec.kwonlyargs]:
            if args and arg in names:
                value = args.pop(0)
            elif arg.arg in kwargs:
                value = kwargs.pop(arg.arg)
            elif arg.arg in defaults:
                value = self.evaluate(defaults[arg.arg], fn.module)
                value = Unknown() if isinstance(value, Depends) or value == Const(None) else value
            else:
                value = Unknown()
            if isinstance(value, Unknown) and not value.strong:
                typed = self._from_annotation(arg.annotation, fn.module)
                value = value if isinstance(typed, Unknown) else typed
            env[arg.arg] = value
        if spec.vararg:
            env[spec.vararg.arg] = Table(args)
        if spec.kwarg:
            env[spec.kwarg.arg] = kwargs
        return env

    @contextmanager
    def _in_thread(self, hopped: bool = True):
        before = self.on_loop, self.hopped
        if self.trace:
            self.trace.uses_thread = True
        self.on_loop, self.hopped = False, hopped or self.hopped
        yield
        self.on_loop, self.hopped = before

    def _call_library(self, name: str, args: list, kwargs: dict, node, module: Module):
        short = name.removeprefix("builtins.")
        if name in known.HOPS and args:
            self._count(node, module, "library")
            with self._in_thread():
                return self.call(args[0], args[1:], kwargs, node, module)
        if name in ("importlib.import_module", "builtins.__import__", "builtins.eval", "builtins.exec"):
            why = "the code is chosen while the program runs"
            self._gap(node, module, None, why)
            return Unknown(why, strong=True)
        self._count(node, module, "library")
        if name in DEPENDS:
            return Depends(args[0] if args else kwargs.get("dependency"))
        if name == "functools.partial" and args:
            return Partial(args[0], args[1:], kwargs)
        if name == "builtins.getattr" and len(args) > 1:
            if isinstance(args[1], Text) and args[1].text:
                return self._attribute(args[0], args[1].text)
            return Unknown("the function is picked by name while the program runs", strong=True)
        if name in ("os.getenv", "os.environ.get") and args and isinstance(args[0], Text):
            default = args[1] if len(args) > 1 else None
            if isinstance(default, Text) and default.text:
                return default
            return Text("", f"${args[0].text}")
        if name in LIMIT_BLOCKS:
            return LibMethod(None, "limit")
        if name in known.SESSION_TYPES:
            return DbSession(known.SESSION_TYPES[name])
        if name == "sqlalchemy.text" or short == "str":
            return args[0] if args else Unknown()
        if name in known.CLIENTS or name in known.SESSION_MAKERS or name in known.ENGINES \
                or name in known.BLOCKING_CLIENTS or name in ("fastapi.FastAPI", "fastapi.APIRouter"):
            lib = Lib(name, args, kwargs)
            if name.startswith("smtplib."):
                self._outside(name, True, args, kwargs, lib, node, module)
            return lib
        root, _, method = name.rpartition(".")
        if root in ("requests", "httpx") and method in known.HTTP or name == "urllib.request.urlopen" or root.startswith("stripe."):
            self._outside(name, True, args, kwargs, None, node, module)
        elif name in known.BLOCKING:
            kind = "sleep" if name == "time.sleep" else "database" if "connect" in name else "program"
            self._site(kind, name, node, module, blocks=True)
        else:
            top = name.split(".")[0]
            if top not in known.JUDGED and top not in sys.stdlib_module_names and self.trace:
                self.trace.unjudged.add(top)
        return Unknown()

    def _call_method(self, fn: LibMethod, args: list, kwargs: dict, node, module: Module):
        owner, name = fn.owner, fn.name
        last = name.split(".")[-1]
        self._count(node, module, "library")
        if isinstance(owner, DbSession):
            return self._session_call(owner, name, args, node, module)
        if last in ("run_in_executor", "submit") and isinstance(owner, Unknown | Lib):
            target = args[1:] if last == "run_in_executor" else args
            if target:
                with self._in_thread():
                    return self.call(target[0], target[1:], {}, node, module)
        if not isinstance(owner, Lib):
            return Unknown()
        ctor = owner.ctor
        if ctor.endswith(".BackgroundTasks") and last == "add_task" and args:
            if isinstance(args[0], Func) and args[0].is_async:
                before, self.on_loop = self.on_loop, True
                self.call(args[0], args[1:], kwargs, node, module)
                self.on_loop = before
            else:
                with self._in_thread():
                    self.call(args[0], args[1:], kwargs, node, module)
        elif ctor in known.ENGINES and last in ("connect", "begin", "raw_connection"):
            session = DbSession(known.ENGINES[ctor])
            self._take(session, f"engine.{last}", node, module)
            return session
        elif ctor in known.SESSION_MAKERS and last == "begin":
            return DbSession(known.SESSION_MAKERS[ctor])
        elif ctor in known.CLIENTS and (ctor not in known.HTTP_ONLY or last in known.HTTP) \
                and last not in ("close", "aclose", "quit"):
            self._outside(f"{ctor}.{name}", known.CLIENTS[ctor], args, kwargs, owner, node, module)
        elif ctor in known.BLOCKING_CLIENTS:
            self._site("database", f"{ctor}.{name}", node, module, blocks=True)
        return Unknown()

    def _session_call(self, session: DbSession, name: str, args: list, node, module: Module):
        first = name.split(".")[0]
        if first in known.SESSION_GIVES_BACK:
            self.held.pop(id(session), None)
        elif first in known.SESSION_TAKES:
            if args and isinstance(args[0], Text) and self.trace:
                self.trace.tables |= {t.split(".")[-1] for t in known.SQL_TABLE.findall(args[0].text)}
            self._take(session, f"session.{first}", node, module)
        elif first in ("begin", "begin_nested"):
            return LibMethod(session, "transaction")
        return Unknown()

    def _take(self, session: DbSession, name: str, node, module: Module) -> None:
        if self.trace:
            self.trace.uses_db = True
        self._site("database", name, node, module, blocks=session.sync)
        self.held.setdefault(id(session), self._step(node, module))
        self._kept_alive = [*getattr(self, "_kept_alive", [])[-200:], session]

    # --- what gets written down ---------------------------------------------------------------

    def _step(self, node, module: Module) -> Step:
        return Step(module.path, getattr(node, "lineno", 0), self.stack[-1][0].qualname if self.stack else "")

    def _chain(self, node) -> list[Step]:
        lines = [line for _, line in self.stack[1:]] + [getattr(node, "lineno", 0)]
        return [Step(fn.module.path, line, fn.qualname) for (fn, _), line in zip(self.stack, lines, strict=True)]

    def _outside(self, name: str, blocks: bool, args: list, kwargs: dict, lib: Lib | None, node, module) -> None:
        given = [kwargs.get("timeout")]
        if lib is not None:
            given.append(lib.kwargs.get("timeout"))
        chosen = next((g for g in given if g is not None), None)
        if chosen is None:
            limited = not name.startswith(known.NO_DEFAULT_LIMIT)
        else:
            limited = chosen != Const(None)
        texts = [a for a in [kwargs.get("url"), *args[:2]] if isinstance(a, Text)]
        if lib is not None:
            texts += [v for v in (lib.kwargs.get("base_url"), *lib.args[:1]) if isinstance(v, Text)]
        host = next((h for h in map(self._host, texts) if h), "")
        if not host and name.startswith("boto3.") and lib and lib.args and isinstance(lib.args[0], Text):
            host = f"aws {lib.args[0].text}"
        self._site("outside", name, node, module, blocks, limited or (self.limited and not blocks), host)

    @staticmethod
    def _host(value: Text) -> str:
        if value.host:
            return value.host
        try:
            return urlsplit(value.text).netloc if "://" in value.text else ""
        except ValueError:
            return ""

    def _site(self, kind, callee, node, module, blocks, limited=True, host="") -> None:
        if self.trace is None:
            return
        key = module.path, node.lineno, node.col_offset, callee, self.on_loop, self.hopped
        site = self.trace.sites.get(key)
        if site is None:
            site = self.trace.sites[key] = Site(kind, callee, module.path, node.lineno, self._chain(node),
                                                self.on_loop, blocks, self.hopped, limited=limited, host=host)
        if self.held and not site.held:
            site.held, site.held_since = True, next(iter(self.held.values()))
        site.limited = site.limited and limited

    def _count(self, node, module: Module | None, what: str) -> None:
        if self.trace is None or not isinstance(node, ast.Call) or module is None:
            return
        key = module.path, node.lineno, node.col_offset
        if self.trace.calls.get(key) != "followed":
            self.trace.calls[key] = what

    def _gap(self, node, module: Module | None, name: str | None, why: str) -> None:
        if self.trace is None:
            return
        if module is None:
            if not self.stack:
                return
            module = self.stack[-1][0].module
        key = module.path, getattr(node, "lineno", 0), getattr(node, "col_offset", 0)
        if isinstance(node, ast.Call) and name is None:
            name = ast.unparse(node.func)[:80]
        self.trace.calls[key] = "gap"
        self.trace.gaps[key] = Gap(module.path, key[1], f"{name}(...)", why)
