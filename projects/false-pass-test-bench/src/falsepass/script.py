"""Runs a test script without running Python: only bench calls, assert, for and whole-number arithmetic."""
import ast
import operator
from dataclasses import dataclass, field

from .module import Bench, BenchError, Budget, Message, NotInBuild, Spec

CALLS = {n for n in vars(Bench) if not n.startswith("_")}
MAX_STEPS = 20_000
MAX_NUMBER = 10**9
MAX_DEPTH = 40

ARITHMETIC = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod}
COMPARE = {ast.Eq: ("==", operator.eq), ast.NotEq: ("!=", operator.ne), ast.Lt: ("<", operator.lt),
           ast.LtE: ("<=", operator.le), ast.Gt: (">", operator.gt), ast.GtE: (">=", operator.ge),
           ast.Is: ("is", operator.is_), ast.IsNot: ("is not", operator.is_not)}
STATEMENTS = (ast.Expr, ast.Assign, ast.Assert, ast.For, ast.Pass)
EXPRESSIONS = (ast.Call, ast.Attribute, ast.Name, ast.Constant, ast.Compare, ast.BinOp, ast.UnaryOp, ast.BoolOp,
               ast.Tuple, ast.List)


class ScriptError(ValueError):
    pass


class _Failed(Exception):
    pass


class _Crash(Exception):
    pass


@dataclass
class Program:
    source: str
    body: list[ast.stmt]


@dataclass
class Outcome:
    result: str  # pass, fail, error or not_in_build
    line: int | None = None
    message: str = ""
    asserts: int = 0
    log: list[tuple[int, str]] = field(default_factory=list)


def parse(source: str) -> Program:
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        raise ScriptError(f"line {e.lineno or 1}: {e.msg}") from None
    except (ValueError, RecursionError, MemoryError):
        raise ScriptError("line 1: this text is not a script") from None
    body = tree.body
    functions = [s for s in body if isinstance(s, ast.FunctionDef)]
    if functions:
        fn = functions[0]
        if len(body) != 1:
            raise ScriptError(f"line {body[1].lineno}: write one test function here and nothing beside it")
        a = fn.args
        if [x.arg for x in a.args] != ["bench"] or a.vararg or a.kwarg or a.kwonlyargs or a.defaults \
                or a.posonlyargs or fn.decorator_list:
            raise ScriptError(f"line {fn.lineno}: a test function takes one argument named bench and no decorator")
        body = fn.body
    if not body:
        raise ScriptError("line 1: the script has no steps")
    seen = {functions[0].lineno} if functions else set()
    for statement in _statements(body):
        _check(statement, seen)
    return Program(source, body)


def _statements(body):
    for s in body:
        yield s
        if isinstance(s, ast.For):
            yield from _statements(s.body)


def _refuse(node: ast.AST, what: str):
    raise ScriptError(f"line {node.lineno}: {what}")


def _check(s: ast.stmt, lines: set[int]) -> None:
    if s.lineno in lines:
        _refuse(s, "put every step on its own line")
    lines.add(s.lineno)
    if not isinstance(s, STATEMENTS):
        _refuse(s, f"{type(s).__name__.lower()} is not supported. A script holds bench calls, assert, for loops "
                   "and whole-number arithmetic")
    parts: list[ast.expr] = []
    if isinstance(s, ast.Expr):
        parts = [s.value]
    elif isinstance(s, ast.Assert):
        parts = [s.test] + ([s.msg] if s.msg else [])
    elif isinstance(s, ast.Assign):
        if len(s.targets) != 1 or not isinstance(s.targets[0], ast.Name) or s.targets[0].id == "bench":
            _refuse(s, "assign to one plain name")
        parts = [s.value]
    elif isinstance(s, ast.For):
        if not isinstance(s.target, ast.Name) or s.target.id == "bench" or s.orelse:
            _refuse(s, "a loop needs one plain name and no else")
        if isinstance(s.iter, ast.Call) and isinstance(s.iter.func, ast.Name) and s.iter.func.id == "range":
            if s.iter.keywords or not 1 <= len(s.iter.args) <= 3:
                _refuse(s, "range takes one to three numbers")
            parts = list(s.iter.args)
        elif isinstance(s.iter, (ast.Tuple, ast.List)):
            parts = [s.iter]
        else:
            _refuse(s, "loop over range(...) or over a list written out in the script")
    for p in parts:
        _check_expression(p, 0)


def _check_expression(e: ast.expr, depth: int) -> None:
    if depth > MAX_DEPTH:
        _refuse(e, "this expression is nested too deeply")
    if not isinstance(e, EXPRESSIONS):
        _refuse(e, f"{type(e).__name__.lower()} is not supported")
    children: list[ast.expr] = []
    if isinstance(e, ast.Call):
        f = e.func
        if not (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "bench"):
            _refuse(e, "only calls on bench are allowed")
        if f.attr not in CALLS:
            _refuse(e, f"the bench has no call {f.attr}. It has: {', '.join(sorted(CALLS))}")
        if any(isinstance(a, ast.Starred) for a in e.args) or any(k.arg is None for k in e.keywords):
            _refuse(e, "star arguments are not supported")
        children = [*e.args, *(k.value for k in e.keywords)]
    elif isinstance(e, ast.Attribute):
        if e.attr not in ("status", "value"):
            _refuse(e, f".{e.attr} is not supported. A message has .status and .value")
        children = [e.value]
    elif isinstance(e, ast.Constant):
        if type(e.value) not in (int, str, bool, type(None), float):
            _refuse(e, "this kind of value is not supported")
        if type(e.value) is int and abs(e.value) > MAX_NUMBER:
            _refuse(e, "this number is too large")
    elif isinstance(e, ast.Compare):
        if any(type(op) not in COMPARE for op in e.ops):
            _refuse(e, "this comparison is not supported")
        children = [e.left, *e.comparators]
    elif isinstance(e, ast.BinOp):
        if type(e.op) not in ARITHMETIC:
            _refuse(e, "this operator is not supported. Use + - * // %")
        children = [e.left, e.right]
    elif isinstance(e, ast.UnaryOp):
        if not isinstance(e.op, (ast.USub, ast.Not)):
            _refuse(e, "this operator is not supported")
        children = [e.operand]
    elif isinstance(e, ast.BoolOp):
        children = e.values
    elif isinstance(e, (ast.Tuple, ast.List)):
        children = e.elts
    for c in children:
        _check_expression(c, depth + 1)


def show(value) -> str:
    return f'"{value}"' if isinstance(value, str) else str(value)


class _Run:
    def __init__(self, bench: Bench):
        self.bench, self.names, self.steps, self.asserts, self.line = bench, {}, 0, 0, 0

    def block(self, body: list[ast.stmt]) -> None:
        for s in body:
            self.line = s.lineno
            self.steps += 1
            self.bench._budget.spend()
            if self.steps > MAX_STEPS:
                raise BenchError(f"the script runs more than {MAX_STEPS} steps")
            if isinstance(s, ast.Expr):
                self.value(s.value)
            elif isinstance(s, ast.Assign):
                self.names[s.targets[0].id] = self.value(s.value)
            elif isinstance(s, ast.Assert):
                self.check(s)
            elif isinstance(s, ast.For):
                self.loop(s)

    def loop(self, s: ast.For) -> None:
        if isinstance(s.iter, ast.Call):
            args = [self.value(a) for a in s.iter.args]
            if any(type(a) is not int for a in args) or (len(args) == 3 and args[2] == 0):
                raise _Crash("range needs whole numbers, and a step other than 0")
            items = range(*args)
        else:
            items = self.value(s.iter)
        for item in items:
            self.names[s.target.id] = item
            self.block(s.body)

    def check(self, s: ast.Assert) -> None:
        self.asserts += 1
        if isinstance(s.test, ast.Compare) and len(s.test.ops) == 1:
            left, right = self.value(s.test.left), self.value(s.test.comparators[0])
            sign, _ = COMPARE[type(s.test.ops[0])]
            if not self.compare(s.test.ops[0], left, right):
                raise _Failed(f"{ast.unparse(s.test.left)} was {show(left)}, the test wants {sign} {show(right)}")
        elif not self.value(s.test):
            raise _Failed(f"{ast.unparse(s.test)} was not true")

    @staticmethod
    def compare(op: ast.cmpop, left, right) -> bool:
        sign, fn = COMPARE[type(op)]
        try:
            return fn(left, right)
        except TypeError:
            raise _Crash(f"{show(left)} {sign} {show(right)} cannot be compared") from None

    def value(self, e: ast.expr):
        if isinstance(e, ast.Constant):
            return e.value
        if isinstance(e, ast.Name):
            if e.id not in self.names:
                raise BenchError(f"the name {e.id} is not set")
            return self.names[e.id]
        if isinstance(e, ast.Call):
            args = [self.value(a) for a in e.args]
            named = {k.arg: self.value(k.value) for k in e.keywords}
            if any(not isinstance(a, (int, str, type(None), float)) for a in [*args, *named.values()]):
                raise BenchError(f"bench.{e.func.attr} takes numbers and names only")
            try:
                return getattr(self.bench, e.func.attr)(*args, **named)
            except TypeError as err:
                raise BenchError(str(err).replace("Bench.", "bench.")) from None
        if isinstance(e, ast.Attribute):
            owner = self.value(e.value)
            if not isinstance(owner, Message):
                raise BenchError(f".{e.attr} works only on what bench.read returns")
            return getattr(owner, e.attr)
        if isinstance(e, ast.Compare):
            left = self.value(e.left)
            for op, right_node in zip(e.ops, e.comparators, strict=True):
                right = self.value(right_node)
                if not self.compare(op, left, right):
                    return False
                left = right
            return True
        if isinstance(e, ast.BoolOp):
            result = None
            for v in e.values:
                result = self.value(v)
                if bool(result) == isinstance(e.op, ast.Or):
                    break
            return result
        if isinstance(e, ast.UnaryOp):
            operand = self.value(e.operand)
            return not operand if isinstance(e.op, ast.Not) else -self.number(operand)
        if isinstance(e, ast.BinOp):
            left, right = self.number(self.value(e.left)), self.number(self.value(e.right))
            if right == 0 and isinstance(e.op, (ast.FloorDiv, ast.Mod)):
                raise _Crash("division by zero")
            return self.number(ARITHMETIC[type(e.op)](left, right))
        return [self.value(x) for x in e.elts]

    @staticmethod
    def number(v) -> int:
        if v is None:  # what the bench answers when nothing happened; Python would stop the test here too
            raise _Crash("there is no number here to count with, the bench answered None")
        if type(v) is not int:
            raise BenchError(f"arithmetic needs a whole number, not {show(v)}")
        if abs(v) > MAX_NUMBER:
            raise BenchError("the number grew too large")
        return v


def run(program: Program, spec: Spec, budget: Budget | None = None) -> Outcome:
    bench = Bench(spec, budget)
    r = _Run(bench)
    out = Outcome("pass")
    try:
        r.block(program.body)
    except (_Failed, _Crash) as e:
        out = Outcome("fail", r.line, str(e))
    except NotInBuild as e:
        out = Outcome("not_in_build", r.line, str(e))
    except BenchError as e:
        out = Outcome("error", r.line, str(e))
    out.asserts, out.log = r.asserts, list(bench._log)
    return out
