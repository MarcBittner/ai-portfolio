"""Parse one-variable linear equations into exact (a, b) = a*x + b per side."""
from __future__ import annotations

import re
from fractions import Fraction

TOKEN = re.compile(r"\s*(\d+(?:\.\d+)?|x|[-+*/()=])")


class ParseError(ValueError):
    pass


def _tokens(text: str) -> list[str]:
    s = text.replace("−", "-").replace("×", "*").replace("÷", "/").replace("X", "x").strip()
    out, pos = [], 0
    while pos < len(s):
        m = TOKEN.match(s, pos)
        if not m:
            raise ParseError(f"cannot read {s[pos:pos + 6]!r}")
        out.append(m.group(1))
        pos = m.end()
        while pos < len(s) and s[pos] == " ":
            pos += 1
    return out


class _Parser:
    def __init__(self, toks: list[str]):
        self.t, self.i = toks, 0

    def peek(self) -> str | None:
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self) -> str:
        tok = self.peek()
        if tok is None:
            raise ParseError("line ends too early")
        self.i += 1
        return tok

    def expr(self):
        node = self.term()
        while self.peek() in ("+", "-"):
            op = self.take()
            node = ("bin", op, node, self.term())
        return node

    def term(self):
        node = self.unary()
        while True:
            nxt = self.peek()
            if nxt in ("*", "/"):
                op = self.take()
                node = ("bin", op, node, self.unary())
            elif nxt is not None and (nxt == "(" or nxt == "x" or nxt[0].isdigit()):
                node = ("bin", "*", node, self.unary())
            else:
                return node

    def unary(self):
        if self.peek() == "-":
            self.take()
            return ("neg", self.unary())
        if self.peek() == "+":
            self.take()
            return self.unary()
        return self.atom()

    def atom(self):
        tok = self.take()
        if tok == "(":
            node = self.expr()
            if self.take() != ")":
                raise ParseError("missing )")
            return node
        if tok == "x":
            return ("var",)
        if tok[0].isdigit():
            return ("num", Fraction(tok))
        raise ParseError(f"unexpected {tok!r}")


Lin = tuple[Fraction, Fraction]


def _add(p: Lin, q: Lin, sign: int = 1) -> Lin:
    return (p[0] + sign * q[0], p[1] + sign * q[1])


def _scale(p: Lin, k: Fraction) -> Lin:
    return (p[0] * k, p[1] * k)


def linear(node, buggy: bool = False) -> Lin:
    """buggy=True multiplies a constant into only the first term of a bracket."""
    kind = node[0]
    if kind == "num":
        return (Fraction(0), node[1])
    if kind == "var":
        return (Fraction(1), Fraction(0))
    if kind == "neg":
        return _scale(linear(node[1], buggy), Fraction(-1))
    _, op, left, right = node
    if op in "+-":
        return _add(linear(left, buggy), linear(right, buggy), 1 if op == "+" else -1)
    if op == "/":
        d = linear(right, buggy)
        if d[0] != 0 or d[1] == 0:
            raise ParseError("can only divide by a number")
        return _scale(linear(left, buggy), 1 / d[1])
    a, b = linear(left, buggy), linear(right, buggy)
    if a[0] == 0:
        return _scale_bracket(b, right, a[1], buggy)
    if b[0] == 0:
        return _scale_bracket(a, left, b[1], buggy)
    raise ParseError("x times x is outside this demo")


def _scale_bracket(lin: Lin, node, k: Fraction, buggy: bool) -> Lin:
    if buggy and node[0] == "bin" and node[1] in "+-":
        first = _scale(linear(node[2], buggy), k)
        rest = linear(node[3], buggy)
        return _add(first, rest, 1 if node[1] == "+" else -1)
    return _scale(lin, k)


Sides = tuple[Fraction, Fraction, Fraction, Fraction]


def parse_equation(text: str, buggy: bool = False) -> Sides:
    toks = _tokens(text)
    if toks.count("=") != 1:
        raise ParseError("each line needs exactly one =")
    k = toks.index("=")
    left, right = toks[:k], toks[k + 1:]
    if not left or not right:
        raise ParseError("both sides of = need something")
    sides = []
    for part in (left, right):
        p = _Parser(part)
        node = p.expr()
        if p.peek() is not None:
            raise ParseError(f"unexpected {p.peek()!r}")
        sides.append(linear(node, buggy))
    return (sides[0][0], sides[0][1], sides[1][0], sides[1][1])


def solset(s: Sides):
    a, b = s[0] - s[2], s[1] - s[3]
    if a != 0:
        return ("one", -b / a)
    return ("all",) if b == 0 else ("none",)


def fmt(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"
