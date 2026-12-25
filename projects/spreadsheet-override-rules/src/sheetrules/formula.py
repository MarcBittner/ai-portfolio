"""A small reader for Excel formulas: enough for a working sheet, and a plain refusal for everything else."""
import math
import re
from decimal import ROUND_DOWN, ROUND_HALF_UP, ROUND_UP, Decimal


class Unsupported(ValueError):
    pass


class CellError(Exception):
    """An Excel error value such as #N/A."""


TOKEN = re.compile(r"""\s*(?:
    (?P<number>\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+)(?![A-Za-z!]) |
    (?P<string>"(?:[^"]|"")*") |
    (?P<ref>(?:(?:'(?:[^']|'')+'|[A-Za-z_][\w.]*)!)?\$?[A-Za-z]{1,3}(?:\$?\d+)?(?::\$?[A-Za-z]{1,3}(?:\$?\d+)?)?(?![\w(\[.])) |
    (?P<name>[A-Za-z_][\w.]*) |
    (?P<op><>|<=|>=|[-+*/^&=<>%(),])
)""", re.VERBOSE)
MAX_RANGE = 200_000  # cells
CELL = re.compile(r"(\$?)([A-Za-z]{1,3})(?:(\$?)(\d+))?$")


def tokens(text):
    out, at = [], 0
    text = text.strip()
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m:
            raise Unsupported(f"the part \"{text[at:at + 20]}\"")
        kind, value = m.lastgroup, m[m.lastgroup]
        if kind == "ref" and value.upper() in ("TRUE", "FALSE"):
            kind = "name"
        if kind == "ref" and not re.search(r"\d|:", value.split("!")[-1]):
            raise Unsupported(f"the name \"{value}\"")
        out.append((kind, value))
        at = m.end()
    return out


def _split_ref(ref):
    sheet, _, cell = ref.rpartition("!")
    return sheet.strip("'").replace("''", "'"), cell.split(":")


def _rewrite(text, change):
    """Apply change(prefix, row) to the row part of every reference, leaving strings alone."""
    def one(m):
        if m.lastgroup != "ref":
            return m[0]
        head, bang, cells = m["ref"].rpartition("!")
        new = ":".join(CELL.sub(lambda c: c[1] + c[2] + (change(c[3], int(c[4])) if c[4] else ""), x)
                       for x in cells.split(":"))
        return m[0].replace(m["ref"], head + bang + new)
    return TOKEN.sub(one, text)


def shift(text, rows):
    """The formula as Excel writes it after copying the cell down by that many rows."""
    return _rewrite(text, lambda fixed, row: f"{fixed}{row if fixed else row + rows}")


def relative(text, row):
    """One shape for a formula that was copied down, whatever row it stands on."""
    return re.sub(r"\s+", "", _rewrite(text, lambda fixed, r: f"{fixed}{r}" if fixed else f"[{r - row}]")).upper()


def refs(text):
    """(sheet, column, row or None) of every reference, ranges by their corners."""
    out = []
    for kind, value in tokens(text):
        if kind == "ref":
            sheet, cells = _split_ref(value)
            for c in cells:
                m = CELL.match(c)
                out.append((sheet, m[2].upper(), int(m[4]) if m[4] else None))
    return out


def col_number(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


def col_letters(n):
    out = ""
    while n:
        n, rest = divmod(n - 1, 26)
        out = chr(65 + rest) + out
    return out


def number(v):
    if v is None or v == "":
        return 0
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return v
    try:
        return float(v)
    except ValueError:
        raise CellError("#VALUE!") from None


def text_of(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    return f"{v:.15g}" if isinstance(v, float) else str(v)


def equal(a, b):
    if a is None or b is None:
        other = b if a is None else a
        return other in (None, "", 0) and other is not False
    if isinstance(a, str) and isinstance(b, str):
        return a.lower() == b.lower()
    if isinstance(a, str) or isinstance(b, str) or isinstance(a, bool) != isinstance(b, bool):
        return False
    return math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12)


def _less(a, b):
    a, b = (0 if x is None and not isinstance(y, str) else "" if x is None else x for x, y in ((a, b), (b, a)))
    rank = lambda x: 2 if isinstance(x, bool) else 1 if isinstance(x, str) else 0
    if rank(a) != rank(b):
        return rank(a) < rank(b)
    return a.lower() < b.lower() if isinstance(a, str) else a < b


def _round(v, digits, how):
    unit = Decimal(1).scaleb(-int(number(digits)))
    out = float((Decimal(repr(float(number(v)))) / unit).quantize(Decimal(1), rounding=how) * unit)
    return int(out) if out.is_integer() else out


class _Range(list):
    """Rows of values."""


class _Reader:
    def __init__(self, text):
        self.toks, self.at = tokens(text), 0
        self.cell = self.last_row = None
        self.offset = 0  # rows between the formula's home and the row it is worked out for

    def peek(self):
        return self.toks[self.at] if self.at < len(self.toks) else (None, None)

    def take(self, value=None):
        kind, got = self.peek()
        if kind is None or value and got != value:
            raise Unsupported("a formula that ends too early" if kind is None else f"\"{got}\"")
        self.at += 1
        return kind, got

    # Each parse step returns a function, so that IF only works out the branch it needs.
    LEVELS = (("=", "<>", "<", ">", "<=", ">="), ("&",), ("+", "-"), ("*", "/"), ("^",))

    def parse(self, level=0):
        if level == len(self.LEVELS):
            return self.unary()
        left = self.parse(level + 1)
        while self.peek()[0] == "op" and self.peek()[1] in self.LEVELS[level]:
            op = self.take()[1]
            left = self.binary(op, left, self.parse(level + 1))
        return left

    @staticmethod
    def binary(op, a, b):
        def run():
            x, y = _one(a()), _one(b())
            if op in ("=", "<>"):
                return equal(x, y) == (op == "=")
            if op in ("<", ">", "<=", ">="):
                if op in ("<", ">"):
                    return _less(x, y) if op == "<" else _less(y, x)
                return not (_less(y, x) if op == "<=" else _less(x, y))
            if op == "&":
                return text_of(x) + text_of(y)
            x, y = number(x), number(y)
            if op == "/" and y == 0:
                raise CellError("#DIV/0!")
            try:
                out = {"+": lambda: x + y, "-": lambda: x - y, "*": lambda: x * y, "/": lambda: x / y,
                       "^": lambda: x**y}[op]()
            except (OverflowError, ZeroDivisionError):
                raise CellError("#NUM!") from None
            if isinstance(out, complex):
                raise CellError("#NUM!")
            return out
        return run

    def unary(self):
        kind, value = self.peek()
        if kind == "op" and value in "+-":
            self.take()
            inner = self.unary()
            return (lambda: -number(_one(inner()))) if value == "-" else inner
        out = self.atom()
        while self.peek() == ("op", "%"):
            self.take()
            out = self.percent(out)
        return out

    @staticmethod
    def percent(inner):
        return lambda: number(_one(inner())) / 100

    def atom(self):
        kind, value = self.take()
        if kind == "number":
            n = float(value)
            n = int(n) if n.is_integer() else n
            return lambda: n
        if kind == "string":
            s = value[1:-1].replace('""', '"')
            return lambda: s
        if kind == "ref":
            return self.reference(value)
        if kind == "name" and value.upper() in ("TRUE", "FALSE"):
            if self.peek() == ("op", "("):  # LibreOffice writes FALSE()
                self.take()
                self.take(")")
            return lambda: value.upper() == "TRUE"
        if kind == "name" and self.peek() == ("op", "("):
            return self.call(value.upper().removeprefix("_XLFN."))
        if (kind, value) == ("op", "("):
            inner = self.parse()
            self.take(")")
            return inner
        raise Unsupported(f"\"{value}\"")

    def row(self, m):
        return int(m[4]) + (0 if m[3] else self.offset)

    def reference(self, value):
        sheet, cells = _split_ref(value)
        a = CELL.match(cells[0])
        if len(cells) == 1:
            return lambda: _raise(self.cell(sheet, a[2].upper(), self.row(a)))
        b = CELL.match(cells[1])

        def run():
            end = self.row(b) if b[4] else self.last_row(sheet)
            if end * (col_number(b[2]) - col_number(a[2]) + 1) > MAX_RANGE:
                raise Unsupported(f"the range {value}, which is too large")
            columns = [col_letters(n) for n in range(col_number(a[2]), col_number(b[2]) + 1)]
            return _Range([self.cell(sheet, c, r) for c in columns] for r in range(self.row(a) if a[4] else 1, end + 1))
        return run

    def call(self, name):
        self.take("(")
        args = []
        while self.peek() != ("op", ")"):
            args.append(self.parse())
            if self.peek() == ("op", ","):
                self.take()
            elif self.peek() != ("op", ")"):
                raise Unsupported(f"\"{self.peek()[1]}\"")
        self.take(")")
        if name not in FUNCTIONS:
            raise Unsupported(f"the function {name}")
        low, high, f = FUNCTIONS[name]
        if not low <= len(args) <= high:
            raise Unsupported(f"{name} with {len(args)} values")
        return lambda: f(*args)


def _raise(v):
    if isinstance(v, str) and re.fullmatch(r"#(N/A|DIV/0!|VALUE!|REF!|NAME\?|NUM!|NULL!)", v):
        raise CellError(v)
    return v


def _one(v):
    if isinstance(v, _Range):
        raise Unsupported("a range where one value is needed")
    return v


def _flat(args):
    for a in args:
        v = a()
        if isinstance(v, _Range):
            yield from (x for row in v for x in row if isinstance(x, (int, float)) and not isinstance(x, bool))
        else:
            yield number(v)


def _find(value, column):
    for i, x in enumerate(column):
        if x is not None and equal(_one(value), x):
            return i
    raise CellError("#N/A")


def _vlookup(value, table, col, exact):
    if number(exact()):
        raise Unsupported("VLOOKUP without exact match")
    rows = table()
    return _raise(rows[_find(value(), [r[0] for r in rows])][int(number(col())) - 1])


def _xlookup(value, keys, results, missing=None):
    try:
        return _raise(results()[_find(value(), [r[0] for r in keys()])][0])
    except CellError:
        if missing is None:
            raise
        return missing()


def _match(value, keys, kind):
    if number(kind()) != 0:
        raise Unsupported("MATCH without exact match")
    return _find(value(), [r[0] for r in keys()]) + 1


def _iferror(a, b):
    try:
        return a()
    except CellError:
        return b()


def _bools(args):
    return [bool(number(_one(a()))) for a in args]


MANY = 255
FUNCTIONS = {
    "IF": (2, 3, lambda c, a, b=lambda: False: a() if number(_one(c())) else b()),
    "AND": (1, MANY, lambda *a: all(_bools(a))), "OR": (1, MANY, lambda *a: any(_bools(a))),
    "NOT": (1, 1, lambda a: not number(a())),
    "ROUND": (2, 2, lambda a, d: _round(_one(a()), d(), ROUND_HALF_UP)),
    "ROUNDUP": (2, 2, lambda a, d: _round(_one(a()), d(), ROUND_UP)),
    "ROUNDDOWN": (2, 2, lambda a, d: _round(_one(a()), d(), ROUND_DOWN)),
    "MIN": (1, MANY, lambda *a: min(_flat(a), default=0)), "MAX": (1, MANY, lambda *a: max(_flat(a), default=0)),
    "SUM": (1, MANY, lambda *a: sum(_flat(a))), "ABS": (1, 1, lambda a: abs(number(_one(a())))),
    "IFERROR": (2, 2, _iferror), "VLOOKUP": (4, 4, _vlookup), "XLOOKUP": (3, 4, _xlookup), "MATCH": (3, 3, _match),
    "INDEX": (2, 2, lambda t, i: _raise(t()[int(number(i())) - 1][0])),
    "LEFT": (2, 2, lambda a, n: text_of(a())[:int(number(n()))]), "TRIM": (1, 1, lambda a: " ".join(text_of(a()).split())),
    "UPPER": (1, 1, lambda a: text_of(a()).upper()), "LEN": (1, 1, lambda a: len(text_of(a()))),
}


class Formula:
    """A formula read once and worked out for any row it is copied to."""

    def __init__(self, text):
        if not text.strip():
            raise Unsupported("an empty formula")
        if len(text) > 2000:
            raise Unsupported("a formula of more than 2,000 characters")
        try:
            self.reader = _Reader(text)
            self.run = self.reader.parse()
        except RecursionError:
            raise Unsupported("a formula nested this deep") from None
        if self.reader.at != len(self.reader.toks):
            raise Unsupported(f"\"{self.reader.peek()[1]}\"")

    def value(self, cell, last_row, offset=0):
        """What Excel would show. cell(sheet, column, row) gives a value; errors come back as "#N/A" and the like."""
        r = self.reader
        before = r.cell, r.last_row, r.offset
        r.cell, r.last_row, r.offset = cell, last_row, offset
        try:
            return _one(self.run())
        except CellError as e:
            return str(e)
        except ArithmeticError:
            return "#NUM!"
        except (IndexError, TypeError, AttributeError):
            return "#VALUE!"
        except RecursionError:
            raise Unsupported("a formula nested this deep") from None
        finally:
            r.cell, r.last_row, r.offset = before


def evaluate(text, cell, last_row):
    return Formula(text).value(cell, last_row)
