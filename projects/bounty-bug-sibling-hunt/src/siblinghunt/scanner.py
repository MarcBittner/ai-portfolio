"""Reads a tool's source and follows ids from its arguments to reads made under the agent's service identity.

Unknown constructs count as unguarded: a false alarm costs a look, a silent miss costs a leak.
"""
import ast
from dataclasses import dataclass, field
from functools import lru_cache

from .rule import READS

ANY = "*"  # stands for "every id", used while the rule does not ask which id was checked
Guards = frozenset  # of ids, each written as ast.dump of the checked expression


@dataclass(frozen=True)
class Finding:
    tool: str
    line: int
    read: str
    arguments: tuple[str, ...]
    via: tuple[str, ...]
    service_line: int
    service_end: int


@dataclass
class State:
    taint: dict[str, frozenset] = field(default_factory=dict)
    alias: dict[str, tuple] = field(default_factory=dict)
    guards: Guards = frozenset()

    def copy(self) -> "State":
        return State(dict(self.taint), dict(self.alias), self.guards)


def merge(states: list) -> State | None:
    live = [s for s in states if s is not None]
    if not live:
        return None
    out = live[0].copy()
    for s in live[1:]:
        for name, params in s.taint.items():
            out.taint[name] = out.taint.get(name, frozenset()) | params
        out.alias = {**s.alias, **out.alias}
        out.guards &= s.guards
    return out


class Walk:
    def __init__(self, tool: str, funcs: dict, rule: frozenset):
        self.tool, self.funcs, self.rule = tool, funcs, rule
        self.found: dict[tuple, Finding] = {}
        self.stack: list[str] = []
        self.exits: list[list[State]] = []
        self.loops: list[list[State]] = []
        self.mentioned: list[Guards] = []

    # names and ids

    def resolve(self, node: ast.AST, st: State) -> tuple[str, ast.Attribute | None]:
        """The dotted path of an expression, and the node where it picked the service identity."""
        if isinstance(node, ast.Name):
            return st.alias.get(node.id, (f"?{node.id}", None))
        if isinstance(node, ast.Attribute):
            base, service = self.resolve(node.value, st)
            return f"{base}.{node.attr}", node if (base, node.attr) == ("ctx", "service") else service
        return "?", None

    def tainted(self, node: ast.AST, st: State) -> frozenset:
        if "variables" not in self.rule:
            return st.taint.get(node.id, frozenset()) if isinstance(node, ast.Name) else frozenset()
        return frozenset().union(*(st.taint.get(n.id, frozenset()) for n in ast.walk(node) if isinstance(n, ast.Name)))

    def bind(self, target: ast.AST, value: ast.AST | None, st: State, keep: bool = False) -> None:
        params = self.tainted(value, st) if value is not None and "variables" in self.rule else frozenset()
        path = self.resolve(value, st) if value is not None and "variables" in self.rule else ("?", None)
        for n in ast.walk(target):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                st.taint[n.id] = params | (st.taint.get(n.id, frozenset()) if keep else frozenset())
                st.alias.pop(n.id, None)
                if target is n and path[0].startswith("ctx"):
                    st.alias[n.id] = path
                st.guards = frozenset(g for g in st.guards if f"id='{n.id}'" not in g)

    # guards

    def guard(self, call: ast.AST, st: State, method: str) -> Guards:
        if not (isinstance(call, ast.Call) and len(call.args) == 2 and self.resolve(call.func, st)[0] == f"ctx.{method}"):
            return frozenset()
        if "user_identity" in self.rule and self.resolve(call.args[0], st)[0] != "ctx.user":
            return frozenset()
        return frozenset({ast.dump(call.args[1]) if "same_id" in self.rule else ANY})

    def test(self, node: ast.AST, st: State) -> tuple[Guards, Guards]:
        """What a condition proves when it is true, and when it is false."""
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            yes, no = self.test(node.operand, st)
            return no, yes
        if isinstance(node, ast.BoolOp):
            parts = [self.test(v, st) for v in node.values]
            every_yes, every_no = [p[0] for p in parts], [p[1] for p in parts]
            if isinstance(node.op, ast.And):
                return frozenset().union(*every_yes), frozenset.intersection(*every_no)
            return frozenset.intersection(*every_yes), frozenset().union(*every_no)
        return self.guard(node, st, "can_read"), frozenset()

    def covered(self, node: ast.AST, st: State) -> bool:
        return bool({ANY, ast.dump(node)} & (st.guards | self.mentioned[-1]))

    # expressions

    def expr(self, node: ast.AST | None, st: State) -> Guards:
        """Visits an expression. Returns the guards that hold once it has run."""
        if node is None:
            return frozenset()
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            st = st.copy()
            for g in node.generators:
                self.expr(g.iter, st)
                self.bind(g.target, g.iter, st)
        for child in ast.iter_child_nodes(node):
            self.expr(child, st)
        if isinstance(node, ast.NamedExpr):
            self.bind(node.target, node.value, st)
        if isinstance(node, ast.Call):
            self.read(node, st)
            return self.guard(node, st, "require_access") | self.helper(node, st)
        return frozenset()

    def read(self, call: ast.Call, st: State) -> None:
        path, service = self.resolve(call.func, st)
        name = path.removeprefix("ctx.service.")
        if service is None or name not in self.rule & READS:
            return
        for arg in [*call.args, *(k.value for k in call.keywords)]:
            params = self.tainted(arg, st)
            if params and not self.covered(arg, st):
                f = Finding(self.tool, call.lineno, name, tuple(sorted(params)), tuple(self.stack[1:]),
                            service.end_lineno, service.end_col_offset)
                self.found.setdefault((f.line, f.service_line, f.service_end), f)

    def helper(self, call: ast.Call, st: State) -> Guards:
        fn = self.funcs.get(call.func.id) if isinstance(call.func, ast.Name) else None
        if fn is None or "helpers" not in self.rule or fn.name in self.stack:
            return frozenset()
        names = [a.arg for a in [*fn.args.posonlyargs, *fn.args.args]]
        passed = {**dict(zip(names, call.args, strict=False)), **{k.arg: k.value for k in call.keywords if k.arg}}
        inner = State()
        for name, arg in passed.items():
            inner.taint[name] = self.tainted(arg, st)
            path = self.resolve(arg, st)
            if path[0].startswith("ctx"):
                inner.alias[name] = path
            if self.covered(arg, st):
                inner.guards |= {ast.dump(ast.Name(name, ast.Load()))}
        out = self.function(fn, inner)
        if out is None:
            return frozenset()
        return frozenset(ast.dump(arg) for name, arg in passed.items()
                         if ast.dump(ast.Name(name, ast.Load())) in out.guards) | (out.guards & {ANY})

    # statements

    def function(self, fn: ast.FunctionDef, st: State) -> State | None:
        self.stack.append(fn.name)
        self.exits.append([])
        self.mentioned.append(frozenset() if "must_stop" in self.rule else frozenset().union(
            *(self.guard(n, st, m) for n in ast.walk(fn) for m in ("can_read", "require_access"))))
        end = self.block(fn.body, st)
        self.mentioned.pop()
        self.stack.pop()
        return merge([end, *self.exits.pop()])

    def block(self, body: list, st: State | None) -> State | None:
        for stmt in body:
            if st is None:
                break
            st = self.stmt(stmt, st)
        return st

    def stmt(self, s: ast.stmt, st: State) -> State | None:
        match s:
            case ast.Expr():
                st.guards |= self.expr(s.value, st)
            case ast.Assign() | ast.AnnAssign():
                proven = self.expr(s.value, st)
                st.guards |= proven
                for target in s.targets if isinstance(s, ast.Assign) else [s.target]:
                    self.expr(target, st)
                    self.bind(target, s.value, st)
            case ast.AugAssign():
                self.expr(s.value, st)
                self.bind(s.target, s.value, st, keep=True)
            case ast.If():
                self.expr(s.test, st)
                yes, no = self.test(s.test, st)
                then, other = st.copy(), st.copy()
                then.guards |= yes
                other.guards |= no
                return merge([self.block(s.body, then), self.block(s.orelse, other)])
            case ast.For() | ast.AsyncFor() | ast.While():
                return self.loop(s, st)
            case ast.With() | ast.AsyncWith():
                for item in s.items:
                    self.expr(item.context_expr, st)
                    if item.optional_vars is not None:
                        self.bind(item.optional_vars, item.context_expr, st)
                # A context manager may swallow the refusal, so a check inside it proves nothing afterwards.
                return merge([st.copy(), self.block(s.body, st)])
            case ast.Try() | ast.TryStar():
                before = st.copy()
                done = self.block(s.body, st)
                failed = merge([before, st, done])
                ends = [self.block(s.orelse, done)] + [self.block(h.body, failed.copy()) for h in s.handlers]
                if s.finalbody:
                    after = merge(ends)
                    self.block(s.finalbody, failed.copy())
                    return self.block(s.finalbody, after)
                return merge(ends)
            case ast.Match():
                self.expr(s.subject, st)
                return merge([st.copy(), *(self.block(c.body, st.copy()) for c in s.cases)])
            case ast.Return():
                self.expr(s.value, st)
                self.exits[-1].append(st)
                return None
            case ast.Raise():
                self.expr(s.exc, st)
                return None
            case ast.Break() | ast.Continue():
                self.loops[-1].append(st)
                return None
            case ast.FunctionDef() | ast.AsyncFunctionDef() | ast.ClassDef():
                pass
            case _:
                for child in ast.iter_child_nodes(s):
                    self.expr(child, st)
        return st

    def loop(self, s: ast.For | ast.AsyncFor | ast.While, st: State) -> State | None:
        after = st
        for _ in range(2):  # the second pass sees names that the first one changed
            inner = after.copy()
            self.loops.append([])
            if isinstance(s, ast.While):
                self.expr(s.test, inner)
                inner.guards |= self.test(s.test, inner)[0]
            else:
                self.expr(s.iter, inner)
                self.bind(s.target, s.iter, inner)
            end = self.block(s.body, inner)
            after = merge([after, end, *self.loops.pop()])
        return self.block(s.orelse, after)


@lru_cache(maxsize=4096)
def scan(source: str, rule: frozenset) -> tuple[Finding, ...]:
    funcs = {n.name: n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}
    found = []
    for fn in funcs.values():
        if any(isinstance(d, ast.Name) and d.id == "agent_tool" for d in fn.decorator_list):
            ctx, *params = [a.arg for a in fn.args.args]
            walk = Walk(fn.name, funcs, rule)
            walk.function(fn, State({p: frozenset({p}) for p in params}, {ctx: ("ctx", None)}))
            found += sorted(walk.found.values(), key=lambda f: f.line)
    return tuple(found)


def use_user_identity(source: str, findings: tuple[Finding, ...]) -> str:
    """The safe default: the flagged read keeps its shape and runs as the user instead of the agent."""
    rows = source.splitlines(keepends=True)
    for line, end in {(f.service_line, f.service_end) for f in findings}:
        row = rows[line - 1]
        rows[line - 1] = row[:end - len("service")] + "as_user" + row[end:]
    return "".join(rows)


def needed(rule: frozenset, sources: list[str], full: frozenset) -> frozenset:
    """The smallest set of changes, dropping one at a time, with which the rule flags every source."""
    want = rule | full
    for change in sorted(full - rule):
        if all(scan(s, want - {change}) for s in sources):
            want -= {change}
    return want - rule
