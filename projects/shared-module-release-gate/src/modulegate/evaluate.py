"""Runs Terraform expressions. Anything it cannot work out raises Unsupported, never a guess."""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable
from contextvars import ContextVar
from typing import Any

from . import hcl

MAX_TEXT = 64_000
MAX_ITEMS = 2_000
BUDGET = 200_000


class Unsupported(Exception):
    """This tool cannot work the value out. Terraform might."""


class TfError(Exception):
    """Terraform itself would stop with this error."""

    def __init__(self, title: str, detail: str):
        super().__init__(f"{title}: {detail}")
        self.title, self.detail = title, detail


class _Unknown:
    """A value that Terraform only learns during apply."""

    def __repr__(self) -> str:
        return "(known after apply)"

    def __deepcopy__(self, memo):
        return self


UNKNOWN = _Unknown()


class TfSet(list):
    """A set, kept sorted and without repeats."""


def make_set(items) -> TfSet:
    seen, out = set(), []
    for item in items:
        if item is UNKNOWN:
            raise Unsupported("a set with a value that is only known after apply")
        key = canonical(item)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return TfSet(sorted(out, key=lambda v: (not isinstance(v, str), canonical(v))))


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, default=str)


def has_unknown(value: Any) -> bool:
    if isinstance(value, dict):
        return any(has_unknown(v) for v in value.values())
    if isinstance(value, list):
        return any(has_unknown(v) for v in value)
    return value is UNKNOWN


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def to_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if is_number(value):
        return str(tidy(value))
    raise TfError("Invalid value", "a string is required here")


def to_number(value: Any):
    if is_number(value):
        return value
    if isinstance(value, str):
        try:
            number = float(value)
        except ValueError:
            number = math.nan
        if math.isfinite(number):
            return tidy(number)
    raise TfError("Invalid value", "a number is required here")


def to_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value in ("true", "false"):
        return value == "true"
    raise TfError("Invalid value", "true or false is required here")


def tidy(value):
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return int(value)
    return value


def equal(a: Any, b: Any) -> bool:
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    return a == b


# ---- type constraints


def convert(value: Any, wanted: Any, where: str) -> Any:
    """Converts a value to a type constraint such as list(string), as Terraform does for inputs."""
    if value is None or value is UNKNOWN or wanted is None:
        return value
    try:
        return _convert(value, wanted, where)
    except TfError as e:
        raise TfError("Invalid value for input variable", f"{where}: {e.detail}") from None


def _convert(value: Any, wanted: Any, where: str) -> Any:
    if value is None or value is UNKNOWN:
        return value
    if isinstance(wanted, hcl.Var):
        simple: dict[str, Callable] = {"string": to_text, "number": to_number, "bool": to_bool}
        if wanted.name == "any":
            return value
        if wanted.name in simple:
            return simple[wanted.name](value)
        if wanted.name in ("list", "set", "map"):
            wanted = hcl.Call(wanted.name, (hcl.Var("any"),))
    if isinstance(wanted, hcl.Call) and len(wanted.args) >= 1:
        kind, inner = wanted.name, wanted.args[0]
        if kind in ("list", "set"):
            if not isinstance(value, list):
                raise TfError("", f"a {kind} is required")
            items = [_convert(v, inner, where) for v in value]
            return make_set(items) if kind == "set" else items
        if kind == "map":
            if not isinstance(value, dict):
                raise TfError("", "a map is required")
            return {k: _convert(v, inner, where) for k, v in value.items()}
        if kind == "tuple" and isinstance(inner, hcl.ListOf):
            if not isinstance(value, list) or len(value) != len(inner.items):
                raise TfError("", f"a tuple of {len(inner.items)} is required")
            return [_convert(v, t, where) for v, t in zip(value, inner.items, strict=True)]
        if kind == "object" and isinstance(inner, hcl.MapOf):
            if not isinstance(value, dict):
                raise TfError("", "an object is required")
            out = {}
            for key, kind_of in inner.items:
                name = key.value
                optional = isinstance(kind_of, hcl.Call) and kind_of.name == "optional" and kind_of.args
                if value.get(name) is not None:
                    out[name] = _convert(value[name], kind_of.args[0] if optional else kind_of, where)
                elif optional:
                    default = Scope().run(kind_of.args[1]) if len(kind_of.args) > 1 else None
                    out[name] = _convert(default, kind_of.args[0], where)
                elif name in value:
                    out[name] = None
                else:
                    raise TfError("", f'attribute "{name}" is required')
            return out
    raise Unsupported("a type constraint this tool does not know")


# ---- functions


def _flat(value: list) -> list:
    out = []
    for item in value:
        if isinstance(item, list):
            out += _flat(item)
        else:
            out.append(item)
    return out


def _merge(*maps):
    out: dict = {}
    for m in maps:
        out.update(m or {})
    return out


def _lookup(m, key, *default):
    if key in m:
        return m[key]
    if default:
        return default[0]
    raise TfError("Error in function call", f'lookup: the map has no key "{key}"')


def _coalesce(*values):
    for v in values:
        if v is not None and v != "":
            return v
    raise TfError("Error in function call", "coalesce: every value is null or empty")


def _element(items, index):
    if not items:
        raise TfError("Error in function call", "element: the list is empty")
    return items[int(index) % len(items)]


def _range(*args):
    start, stop, step = {1: (0, *args, 1), 2: (*args, 1), 3: args}[len(args)]
    step = step if len(args) == 3 or start <= stop else -1
    if step == 0 or abs((stop - start) / step) > MAX_ITEMS:
        raise Unsupported("a range this long")
    out = []
    while (start < stop) if step > 0 else (start > stop):
        out.append(tidy(start))
        start += step
    return out


def _one(items):
    if len(items) > 1:
        raise TfError("Error in function call", "one: the list has more than one element")
    return items[0] if items else None


def _format(spec, *args):
    out, i, left = "", 0, list(args)
    while i < len(spec):
        c = spec[i]
        verb = spec[i + 1 : i + 2]
        if c != "%":
            out += c
            i += 1
        elif verb == "%":
            out += "%"
            i += 2
        elif verb in ("s", "d", "v"):
            if not left:
                raise TfError("Error in function call", "format: not enough arguments")
            value = left.pop(0)
            out += to_text(to_number(value) if verb == "d" else value)
            i += 2
        else:
            raise Unsupported(f"format with %{verb}")
    if left:
        raise TfError("Error in function call", "format: too many arguments")
    return out


def _replace(text, old, new):
    if len(old) > 1 and old.startswith("/") and old.endswith("/"):
        raise Unsupported("replace with a pattern")
    if (text.count(old) + 1) * len(new) > MAX_TEXT:
        raise Unsupported("a text this long")
    return text.replace(old, new)


def _distinct(items):
    out: dict = {}
    for item in items:
        out.setdefault(canonical(item), item)
    return list(out.values())


def _no_json(value):
    raise Unsupported("jsonencode of a whole resource")


def _jsonencode(value):
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=_no_json)
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _tomap(value):
    if not isinstance(value, dict):
        raise TfError("Error in function call", "tomap: a map is required")
    return value


def _slice(items, start, stop):
    if not 0 <= start <= stop <= len(items):
        raise TfError("Error in function call", "slice: the range is outside the list")
    return items[start:stop]


FUNCTIONS: dict[str, Callable] = {
    "abs": abs,
    "alltrue": lambda xs: all(to_bool(x) for x in xs),
    "anytrue": lambda xs: any(to_bool(x) for x in xs),
    "ceil": math.ceil,
    "coalesce": _coalesce,
    "coalescelist": lambda *xs: next((x for x in xs if x), []),
    "compact": lambda xs: [x for x in xs if x not in (None, "")],
    "concat": lambda *xs: [i for x in xs for i in x],
    "contains": lambda xs, v: any(equal(x, v) for x in xs),
    "distinct": _distinct,
    "element": _element,
    "endswith": lambda t, s: t.endswith(s),
    "flatten": _flat,
    "floor": math.floor,
    "format": _format,
    "join": lambda sep, *xs: sep.join(to_text(i) for x in xs for i in x),
    "jsonencode": _jsonencode,
    "keys": lambda m: sorted(m),
    "length": len,
    "lookup": _lookup,
    "lower": lambda t: t.lower(),
    "max": max,
    "merge": _merge,
    "min": min,
    "one": _one,
    "range": _range,
    "replace": _replace,
    "reverse": lambda xs: list(reversed(xs)),
    "setintersection": lambda a, *bs: make_set(x for x in a if all(any(equal(x, y) for y in b) for b in bs)),
    "setsubtract": lambda a, b: make_set(x for x in a if not any(equal(x, y) for y in b)),
    "setunion": lambda *xs: make_set(i for x in xs for i in x),
    "slice": _slice,
    "sort": lambda xs: sorted(to_text(x) for x in xs),
    "split": lambda sep, t: t.split(sep) if sep else list(t),
    "startswith": lambda t, s: t.startswith(s),
    "sum": lambda xs: tidy(sum(to_number(x) for x in xs)),
    "tobool": to_bool,
    "tolist": list,
    "tomap": _tomap,
    "tonumber": to_number,
    "toset": make_set,
    "tostring": to_text,
    "trimprefix": lambda t, p: t.removeprefix(p),
    "trimspace": lambda t: t.strip(),
    "trimsuffix": lambda t, s: t.removesuffix(s),
    "upper": lambda t: t.upper(),
    "values": lambda m: [m[k] for k in sorted(m)],
    "zipmap": lambda ks, vs: dict(zip(ks, vs, strict=True)),
}


DEADLINE: ContextVar[float] = ContextVar("deadline", default=math.inf)


class Budget:
    """Pasted code must not be able to keep the server busy or fill its memory."""

    def __init__(self):
        self.left, self.deadline = BUDGET, DEADLINE.get()

    def spend(self, amount: int = 1):
        self.left -= amount
        if self.left < 0:
            raise Unsupported("an expression this large")
        if self.left % 64 == 0 and time.monotonic() > self.deadline:
            raise Unsupported("more work than one check may take")


class Scope:
    """Evaluates expressions. `lookup(root)` returns the object behind var, local, each or a resource type."""

    def __init__(self, lookup: Callable[[str], Any] | None = None, budget: Budget | None = None):
        self.lookup = lookup or self._nothing
        self.budget = budget or Budget()

    @staticmethod
    def _nothing(root: str):
        raise Unsupported(f"a reference to {root}")

    def child(self, names: dict[str, Any]) -> Scope:
        return Scope(lambda root: names[root] if root in names else self.lookup(root), self.budget)

    def run(self, node: Any) -> Any:
        self.budget.spend()
        value = getattr(self, "_" + type(node).__name__.lower())(node)
        if isinstance(value, str) and len(value) > MAX_TEXT:
            raise Unsupported("a text this long")
        if isinstance(value, (list, dict)):
            self._weigh(value)
        return value

    def _weigh(self, value: Any):
        self.budget.spend(len(value))
        for item in value.values() if isinstance(value, dict) else value:
            if isinstance(item, (list, dict)):
                self._weigh(item)

    def _lit(self, node):
        return node.value

    def _notsupported(self, node):
        raise Unsupported(node.what)

    def _template(self, node):
        out = [p if isinstance(p, str) else self.run(p) for p in node.parts]
        if any(p is UNKNOWN for p in out):
            return UNKNOWN
        if any(p is None for p in out):
            raise TfError("Invalid template interpolation value", "a null value cannot be part of a string")
        return "".join(to_text(p) for p in out)

    def _var(self, node):
        return self.lookup(node.name)

    def _attr(self, node):
        of = self.run(node.of)
        return self._pick(of, node.name)

    def _pick(self, of, name):
        if of is UNKNOWN:
            return UNKNOWN
        if callable(getattr(of, "member", None)):
            return of.member(name)
        if isinstance(of, dict):
            if name in of:
                return of[name]
            raise TfError("Unsupported attribute", f'this object has no attribute "{name}"')
        raise TfError("Unsupported attribute", f'cannot read "{name}" from this value')

    def _index(self, node):
        of, key = self.run(node.of), self.run(node.key)
        if of is UNKNOWN or key is UNKNOWN:
            return UNKNOWN
        if isinstance(of, TfSet):
            raise TfError("Invalid index", "elements of a set have no index")
        if isinstance(of, list):
            i = to_number(key)
            if not isinstance(i, int) or not 0 <= i < len(of):
                raise TfError("Invalid index", f"the list has {len(of)} elements, index {to_text(key)} is outside it")
            return of[i]
        if isinstance(of, dict):
            if to_text(key) not in of:
                raise TfError("Invalid index", f'the map has no key "{to_text(key)}"')
            return of[to_text(key)]
        raise Unsupported("an index into this value")

    def _splat(self, node):
        of = self.run(node.of)
        if of is UNKNOWN:
            return UNKNOWN
        items = of if isinstance(of, list) else [] if of is None else [of]
        for name in node.then:
            items = [self._pick(i, name) for i in items]
        return list(items)

    def _unary(self, node):
        value = self.run(node.of)
        if value is UNKNOWN:
            return UNKNOWN
        return not to_bool(value) if node.op == "!" else -to_number(value)

    def _binary(self, node):
        a, b = self.run(node.left), self.run(node.right)
        op = node.op
        if op in ("==", "!="):
            if has_unknown(a) or has_unknown(b):
                return UNKNOWN
            return equal(a, b) == (op == "==")
        if a is UNKNOWN or b is UNKNOWN:
            return UNKNOWN
        if op in ("&&", "||"):
            a, b = to_bool(a), to_bool(b)
            return a and b if op == "&&" else a or b
        a, b = to_number(a), to_number(b)
        if op in "/%" and b == 0:
            raise TfError("Division by zero", "cannot divide by zero")
        if op == "*" and abs(a) * abs(b) > 1e30:
            raise Unsupported("a number this large")
        return tidy({
            "+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b, "/": lambda: a / b,
            "%": lambda: math.fmod(a, b), "<": lambda: a < b, ">": lambda: a > b, "<=": lambda: a <= b,
            ">=": lambda: a >= b}[op]())

    def _cond(self, node):
        test = self.run(node.test)
        if test is UNKNOWN:
            return UNKNOWN
        return self.run(node.yes if to_bool(test) else node.no)

    def _listof(self, node):
        return [self.run(i) for i in node.items]

    def _mapof(self, node):
        out = {}
        for key, value in node.items:
            k = self.run(key)
            if k is UNKNOWN:
                raise Unsupported("a map key that is only known after apply")
            out[to_text(k)] = self.run(value)
        return out

    def _for(self, node):
        source = self.run(node.source)
        if source is UNKNOWN:
            return UNKNOWN
        if isinstance(source, dict):
            pairs = [(k, source[k]) for k in sorted(source)]
        elif isinstance(source, TfSet):
            pairs = [(v, v) for v in source]
        elif isinstance(source, list):
            pairs = list(enumerate(source))
        else:
            raise TfError("Iteration over non-iterable value", "for needs a list, a set or a map")
        out: Any = [] if node.key is None else {}
        for k, v in pairs:
            names = {node.names[0]: v} if len(node.names) == 1 else {node.names[0]: k, node.names[1]: v}
            inner = self.child(names)
            if node.test is not None:
                keep = inner.run(node.test)
                if keep is UNKNOWN:
                    raise Unsupported("a filter that is only known after apply")
                if not to_bool(keep):
                    continue
            value = inner.run(node.value)
            if node.key is None:
                out.append(value)
                continue
            key = inner.run(node.key)
            if key is UNKNOWN:
                raise Unsupported("a map key that is only known after apply")
            key = to_text(key)
            if node.group:
                out.setdefault(key, []).append(value)
            elif key in out:
                raise TfError("Duplicate object key", f'two elements produce the key "{key}"')
            else:
                out[key] = value
        return out

    def _call(self, node):
        if node.name in ("try", "can"):
            return self._try(node)
        if node.name not in FUNCTIONS:
            raise Unsupported(f"the function {node.name}()")
        args = [self.run(a) for a in node.args]
        if node.spread:
            if not isinstance(args[-1], list):
                raise Unsupported("this use of ...")
            args = [*args[:-1], *args[-1]]
        if any(has_unknown(a) for a in args):
            whole = any(a is UNKNOWN for a in args)
            if not whole and node.name in ("length", "concat", "tolist", "merge", "element", "lookup", "keys"):
                pass
            else:
                return UNKNOWN
        self.budget.spend(sum(len(a) for a in args if isinstance(a, (list, dict, str))) // 50)
        try:
            return FUNCTIONS[node.name](*args)
        except (TfError, Unsupported):
            raise
        except (TypeError, ValueError, AttributeError, KeyError, OverflowError):
            raise TfError("Error in function call", f"{node.name}() does not accept these arguments") from None

    def _try(self, node):
        for arg in node.args:
            try:
                value = self.run(arg)
            except TfError:
                continue
            return True if node.name == "can" else value
        if node.name == "can":
            return False
        raise TfError("Error in function call", "try: no argument could be evaluated")
