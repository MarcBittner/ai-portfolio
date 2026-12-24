"""Encoded queries as condition trees with three answers: yes, no, depends on the record.

A tree is a tuple: ("and", [..]), ("or", [..]), ("not", tree), ("atom", field, op, value, "cur" | "prev"),
("true",), ("unknown", reason).
"""
import itertools
import re

ANY = None  # any value is possible
EMPTY = frozenset({""})
TRUE = ("true",)
FALSE = ("not", TRUE)
MAYBE_TREE = ("unknown", "decided while the script runs")
MAX_QUERY = 8000
YES, NO, DEPENDS = "yes", "no", "depends"

SUPPORTED = ["NOT LIKE", "NOT IN", "ISNOTEMPTY", "ISEMPTY", "STARTSWITH", "ENDSWITH", "CHANGESFROM", "CHANGESTO",
             "VALCHANGES", "CHANGES", "ANYTHING", "LIKE", "IN", "!=", "<=", ">=", "=", "<", ">"]
_ATOM = re.compile(r"^([a-z0-9_.]+?)(" + "|".join(re.escape(o) for o in SUPPORTED) + r")(.*)$", re.S)
_LOOKS_LIKE_IN = re.compile(r"^[a-z0-9_.]+?INSTANCEOF")
CHANGE_OPS = {"CHANGES", "VALCHANGES", "CHANGESTO", "CHANGESFROM"}
USER_CALLS = {"javascript:gs.getUserID()", "javascript:gs.getUserID();"}


class Row:
    """What is known about one record: for each field the values it can have, ANY, or the default."""

    def __init__(self, values=None, default=EMPTY, touched=()):
        self.values = {k: v if v is ANY or isinstance(v, frozenset) else frozenset({v})
                       for k, v in (values or {}).items()}
        self.default = default
        self.touched = set(touched)
        self.widened = False  # code that could not be read may have changed any field

    def get(self, field: str):
        return self.values.get(field, self.default)

    def write(self, sent: dict, maybe: bool = False) -> "Row":
        new = Row(self.values, self.default, self.touched)
        new.widened = self.widened
        for field, value in sent.items():
            value = value if value is ANY or isinstance(value, frozenset) else frozenset({value})
            if maybe and value is not ANY:
                old = self.get(field)
                value = ANY if old is ANY else value | old
            new.values[field] = value
            new.touched.add(field)
        return new

    def widen(self) -> "Row":
        same = {k: v for k, v in self.values.items() if k in ("sys_id", "number", "sys_class_name")}
        new = Row(same, ANY, self.touched)
        new.widened = True
        return new

    def one(self, field: str) -> str | None:
        v = self.get(field)
        return next(iter(v)) if v is not ANY and len(v) == 1 else None

    def key(self):
        return tuple(sorted((k, "*" if v is ANY else tuple(sorted(v))) for k, v in self.values.items())), \
            tuple(sorted(self.touched)), self.widened


def parse(query: str) -> tuple:
    if len(query or "") > MAX_QUERY:
        return ("unknown", "a condition too long to read")
    groups = []
    for part in re.split(r"\^NQ", (query or "").strip()):
        terms: list = []
        for token in re.split(r"(?<!\^)\^(?!\^)", part):
            token = token.replace("^^", "^")
            if token in ("", "EQ") or re.match(r"(ORDERBY|GROUPBY|TRENDBY)", token):
                continue
            alternative = token.startswith("OR")
            atom = _atom(token[2:] if alternative else token)
            if alternative and terms:
                last = terms[-1]
                terms[-1] = ("or", [*last[1], atom]) if last[0] == "or" else ("or", [last, atom])
            else:
                terms.append(atom)
        groups.append(conj(terms))
    return groups[0] if len(groups) == 1 else ("or", groups)


def _atom(token: str) -> tuple:
    known = _ATOM.match(token)
    if known and not _LOOKS_LIKE_IN.match(token):
        return ("atom", known[1], known[2], known[3], "cur")
    return ("unknown", f"query operator not read: {token[:80]}")


def conj(terms: list) -> tuple:
    terms = [t for t in terms if t != TRUE]
    return TRUE if not terms else terms[0] if len(terms) == 1 else ("and", terms)


def atoms(tree: tuple) -> list:
    if tree[0] in ("and", "or"):
        return [a for t in tree[1] for a in atoms(t)]
    return atoms(tree[1]) if tree[0] == "not" else [tree] if tree[0] in ("atom", "unknown") else []


def _flip(answer: str) -> str:
    return {YES: NO, NO: YES}.get(answer, DEPENDS)


def evaluate(tree: tuple, cur: Row, prev: Row | None = None, user: str | None = None, insert: bool = False) -> str:
    kind = tree[0]
    if kind == "true":
        return YES
    if kind == "unknown":
        return DEPENDS
    if kind == "not":
        return _flip(evaluate(tree[1], cur, prev, user, insert))
    if kind in ("and", "or"):
        answers = [evaluate(t, cur, prev, user, insert) for t in tree[1]]
        stop, rest = (NO, YES) if kind == "and" else (YES, NO)
        return stop if stop in answers else DEPENDS if DEPENDS in answers else rest
    _, field, op, value, which = tree
    if op in CHANGE_OPS:
        return _changed(field, op, value, cur, prev, insert)
    row = cur if which == "cur" else prev
    if row is None:
        return DEPENDS
    if value.startswith("javascript:"):
        if value not in USER_CALLS or user is None:
            return DEPENDS
        value = user
    if op == "ANYTHING":
        return YES
    if "." in field and field not in row.values:
        return DEPENDS
    have = row.get(field)
    if have is ANY:
        return DEPENDS
    return _all(test(v, op, value) for v in have)


def _all(results) -> str:
    seen = set(results)
    return YES if seen == {True} else NO if seen == {False} else DEPENDS


def _changed(field: str, op: str, value: str, cur: Row, prev: Row | None, insert: bool) -> str:
    if insert:
        prev = Row()
    elif field not in cur.touched and not cur.widened:
        return NO
    now, before = cur.get(field), prev.get(field) if prev else ANY
    if op == "CHANGESTO" and now is not ANY and value not in now:
        return NO
    if op == "CHANGESFROM" and before is not ANY and value not in before:
        return NO
    if now is ANY or before is ANY:
        return DEPENDS
    wanted = {"CHANGESTO": lambda a, b: b == value, "CHANGESFROM": lambda a, b: a == value}.get(op, lambda a, b: True)
    return _all(a != b and wanted(a, b) for a in before for b in now)


def test(have: str, op: str, want: str) -> bool:
    if op == "ISEMPTY":
        return have == ""
    if op == "ISNOTEMPTY":
        return have != ""
    if op == "=":
        return have == want
    if op == "#=":  # a script compares a field with a number
        try:
            return float(have or 0) == float(want)
        except ValueError:
            return False
    if op == "!=":
        return have != want
    if op == "IN":
        return have in want.split(",")
    if op == "NOT IN":
        return have not in want.split(",")
    low, low_want = have.lower(), want.lower()
    if op in ("LIKE", "NOT LIKE"):
        return (low_want in low) == (op == "LIKE")
    if op == "STARTSWITH":
        return low.startswith(low_want)
    if op == "ENDSWITH":
        return low.endswith(low_want)
    if have == "":
        return False
    try:
        a, b = float(have), float(want)
    except ValueError:
        a, b = have, want
    return {"<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]


test.__test__ = False  # the name is not a pytest test


def implies(premise: tuple, conclusion: tuple, base: Row, limit: int = 4000) -> bool:
    """True when every record the premise can hold for also meets the conclusion. Tries the values that matter."""
    if premise == conclusion or conclusion == TRUE:
        return True
    leaves = atoms(premise) + atoms(conclusion)
    if any(a[0] == "unknown" or a[3].startswith("javascript:") or "." in a[1] for a in leaves):
        return False
    points: dict = {}
    for _, field, op, value, which in leaves:
        for side in ({"cur", "prev"} if op in CHANGE_OPS else {which}):
            values = points.setdefault((side, field), {"", "~other"})
            values.update(value.split(",") if "IN" in op else [value])
            if op in ("<", ">", "<=", ">=") and re.fullmatch(r"-?\d+", value):
                values.update({str(int(value) - 1), str(int(value) + 1)})
    keys, domains, size = list(points), [], 1
    for side, field in keys:
        known = base.get(field) if side == "cur" and field in base.values else ANY
        domains.append(sorted(points[side, field] if known is ANY else known))
        size *= len(domains[-1])
    if size > limit:
        return False
    for combo in itertools.product(*domains):
        sides: dict = {"cur": {}, "prev": {}}
        for (side, field), value in zip(keys, combo, strict=True):
            sides[side][field] = value
        for field in sides["prev"].keys() - base.touched:
            sides["cur"][field] = sides["prev"][field]
        prev, cur = Row(sides["prev"], ANY), Row(sides["cur"], ANY, base.touched)
        if evaluate(premise, cur, prev) != NO and evaluate(conclusion, cur, prev) != YES:
            return False
    return True


def text(tree: tuple) -> str:
    """The tree in words, for the report."""
    kind = tree[0]
    if kind == "true":
        return "always"
    if kind == "unknown":
        return tree[1]
    if kind == "not":
        return f"not ({text(tree[1])})"
    if kind in ("and", "or"):
        return f" {kind} ".join(f"({text(t)})" if t[0] in ("and", "or") else text(t) for t in tree[1])
    _, field, op, value, which = tree
    words = {"=": "is", "#=": "is", "!=": "is not",
             "ISEMPTY": "is empty", "ISNOTEMPTY": "is not empty", "CHANGES": "changes",
             "VALCHANGES": "changes", "CHANGESTO": "changes to", "CHANGESFROM": "changes from", "IN": "is one of",
             "NOT IN": "is none of", "LIKE": "contains", "NOT LIKE": "does not contain", "STARTSWITH": "starts with",
             "ENDSWITH": "ends with"}
    value = "the person who writes" if value in USER_CALLS else value
    return f"{'previous ' if which == 'prev' else ''}{field} {words.get(op, op)} {value}".strip()
