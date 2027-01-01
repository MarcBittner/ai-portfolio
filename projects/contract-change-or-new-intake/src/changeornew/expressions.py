"""The part of the Workflow Definition Language expression syntax that the flow file uses."""

import datetime as dt
import json
import re
from urllib.parse import unquote


class Unsupported(Exception):
    """The file asks for something this runner does not know."""


class ExpressionError(Exception):
    """A function was given a value it cannot work on, as a failed action in a flow."""


TOKEN = re.compile(
    r"\s*(?:(?P<str>'(?:[^']|'')*')|(?P<num>-?\d+(?:\.\d+)?)|(?P<name>\$?[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<sym>\?\[|\[|\]|\(|\)|,))")


def tokens(text):
    out, pos = [], 0
    text = text.rstrip()
    while pos < len(text):
        match = TOKEN.match(text, pos)
        if not match:
            raise Unsupported(f"This runner cannot read the expression: {text}")
        out.append((match.lastgroup, match.group(match.lastgroup)))
        pos = match.end()
    return out


def _format_date(value, pattern):
    day = dt.date.fromisoformat(str(value)[:10])
    forms = {
        "yyyy-MM-dd": day.isoformat(),
        "dddd": day.strftime("%A"),
        "MMMM": day.strftime("%B"),
        "MMM": day.strftime("%b"),
        "%d": str(day.day),
        "M/d": f"{day.month}/{day.day}",
        "d MMMM yyyy": f"{day.day} {day.strftime('%B')} {day.year}",
    }
    if pattern not in forms:
        raise Unsupported(f"This runner does not know the date format '{pattern}'.")
    return forms[pattern]


def _text(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, (dict, list)):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return str(value)


def _contains(collection, item):
    if collection is None:
        return False
    if isinstance(collection, str):
        return _text(item) in collection
    return item in collection


def _union(*lists):
    out = []
    for one in lists:
        for item in one or []:
            if item not in out:
                out.append(item)
    return out


FUNCTIONS = {
    "and": lambda *a: all(a),
    "or": lambda *a: any(a),
    "not": lambda a: not a,
    "equals": lambda a, b: a == b,
    "greater": lambda a, b: a > b,
    "greaterOrEquals": lambda a, b: a >= b,
    "less": lambda a, b: a < b,
    "lessOrEquals": lambda a, b: a <= b,
    "if": lambda test, yes, no: yes if test else no,
    "empty": lambda a: a is None or a == "" or a == [] or a == {},
    "contains": _contains,
    "coalesce": lambda *a: next((x for x in a if x is not None), None),
    "concat": lambda *a: "".join(_text(x) for x in a),
    "toLower": lambda a: a.lower(),
    "trim": lambda a: a.strip(),
    "replace": lambda a, old, new: a.replace(old, new),
    "split": lambda a, sep: a.split(sep),
    "join": lambda a, sep: sep.join(_text(x) for x in a),
    "substring": lambda a, start, length: a[start:start + length],
    "string": _text,
    "length": len,
    "first": lambda a: a[0] if a else None,
    "last": lambda a: a[-1] if a else None,
    "sort": lambda a, key: sorted(a or [], key=lambda x: x[key]),
    "union": _union,
    "createArray": lambda *a: list(a),
    "add": lambda a, b: a + b,
    "sub": lambda a, b: a - b,
    "float": lambda a: float(a),
    "json": lambda a: json.loads(a),
    "setProperty": lambda obj, key, value: {**obj, key: value},
    "decodeUriComponent": unquote,
    "formatDateTime": _format_date,
}


class Evaluator:
    """Evaluates one expression. `context` supplies the functions that look at the run."""

    def __init__(self, context):
        self.context = context

    def value(self, node):
        """Resolves a JSON value from the file: strings may be, or may hold, expressions."""
        if isinstance(node, dict):
            return {key: self.value(item) for key, item in node.items()}
        if isinstance(node, list):
            return [self.value(item) for item in node]
        if not isinstance(node, str):
            return node
        if node.startswith("@@"):
            return node[1:]
        if node.startswith("@") and not node.startswith("@{"):
            return self.run(node[1:])
        return re.sub(r"@\{([^}]*)\}", lambda m: _text(self.run(m.group(1))), node)

    def run(self, text):
        parts = tokens(text)
        result, rest = self._parse(parts, 0)
        if rest != len(parts):
            raise Unsupported(f"This runner cannot read the expression: {text}")
        return result

    def _parse(self, parts, i):
        kind, word = parts[i]
        if kind == "str":
            value, i = word[1:-1].replace("''", "'"), i + 1
        elif kind == "num":
            value, i = float(word) if "." in word else int(word), i + 1
        elif kind == "name" and word in ("null", "true", "false"):
            value, i = {"null": None, "true": True, "false": False}[word], i + 1
        elif kind == "name" and i + 1 < len(parts) and parts[i + 1][1] == "(":
            args, i = [], i + 2
            while parts[i][1] != ")":
                arg, i = self._parse(parts, i)
                args.append(arg)
                if parts[i][1] == ",":
                    i += 1
            value, i = self._call(word, args), i + 1
        else:
            raise Unsupported(f"This runner cannot read '{word}' here.")
        while i < len(parts) and parts[i][1] in ("?[", "["):
            key, i = self._parse(parts, i + 1)
            i += 1  # the closing bracket
            if value is not None:
                if isinstance(value, dict):
                    value = value.get(key)
                else:
                    value = value[key] if isinstance(key, int) and 0 <= key < len(value) else None
        return value, i

    def _call(self, name, args):
        function = self.context.get(name) or FUNCTIONS.get(name)
        if function is None:
            raise Unsupported(f"This runner does not know the function '{name}'.")
        try:
            return function(*args)
        except Unsupported:
            raise
        except Exception as error:
            raise ExpressionError(f"{name}() failed: {error}") from error
