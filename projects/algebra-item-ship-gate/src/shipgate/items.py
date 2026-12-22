"""Item generators (two versions) and an independent verifier that never trusts the generator's key."""
from __future__ import annotations

import random
import re
from dataclasses import asdict, dataclass
from fractions import Fraction

SKILLS = {
    "one-step": "Pre-Algebra: one-step equations",
    "two-step": "Pre-Algebra: two-step equations",
    "both-sides": "College Algebra: variables on both sides",
    "distribute": "College Algebra: distribute, then solve",
}
DIFFICULTY = {"one-step": -1.2, "two-step": -0.3, "both-sides": 0.5, "distribute": 1.1}


@dataclass
class Item:
    id: str
    skill: str
    equation: str
    choices: list[str]
    key: str
    difficulty: float

    def public(self) -> dict:
        d = asdict(self)
        d.pop("key")
        return d


def _side(a: int, b: int) -> str:
    head = "x" if a == 1 else "-x" if a == -1 else f"{a}x"
    return head if b == 0 else f"{head} {'+' if b > 0 else '-'} {abs(b)}"


def _nonzero(r: random.Random, lo: int, hi: int) -> int:
    return r.choice([n for n in range(lo, hi + 1) if n])


def generate(version: str, skill: str, seed: int) -> Item:
    """v1 has the two defects a first prototype tends to have: a sign slip when the constant is
    negative, and distractors that can repeat the key. v2 fixes both."""
    r = random.Random(f"{skill}:{seed}")
    x = _nonzero(r, -9, 9)
    a = _nonzero(r, 2, 9)
    b = _nonzero(r, -12, 12)
    if skill == "one-step":
        eq = f"{_side(1, b)} = {x + b}"
        rhs, coeff, const = x + b, 1, b
    elif skill == "two-step":
        eq = f"{_side(a, b)} = {a * x + b}"
        rhs, coeff, const = a * x + b, a, b
    elif skill == "both-sides":
        c = r.choice([n for n in range(-6, 7) if n not in (0, a)])
        d = (a - c) * x + b
        eq = f"{_side(a, b)} = {_side(c, d)}"
        rhs, coeff, const = d, a - c, b
    else:
        eq = f"{a}({_side(1, b)}) = {a * (x + b)}"
        rhs, coeff, const = a * (x + b), a, a * b
    key = Fraction(x)
    if version == "v1" and const < 0:
        key = Fraction(rhs + const, coeff)
    wrong = [key + 1, key - 1, -key, Fraction(rhs - const), Fraction(rhs + const, coeff)]
    if version != "v1":
        wrong = [w for i, w in enumerate(wrong) if w != key and w not in wrong[:i]]
        n = 2
        while len(wrong) < 3:
            if key + n not in wrong:
                wrong.append(key + n)
            n += 1
    r.shuffle(wrong)
    choices = [str(key)] + [str(w) for w in wrong[:3]]
    r.shuffle(choices)
    return Item(f"{version}-{skill}-{seed}", skill, eq, choices, str(key), DIFFICULTY[skill])


_TERM = re.compile(r"([+-]?)\s*(\d*)(x?)")


def _linear(expr: str, x: Fraction) -> Fraction:
    m = re.fullmatch(r"(\d+)\((.*)\)", expr.strip())
    if m:
        return int(m[1]) * _linear(m[2], x)
    total = Fraction(0)
    for sign, num, var in _TERM.findall(expr.replace(" ", "")):
        if not num and not var:
            continue
        value = Fraction(int(num) if num else 1) * (x if var else 1)
        total += -value if sign == "-" else value
    return total


def satisfies(equation: str, value: str) -> bool:
    left, right = equation.split("=")
    x = Fraction(value)
    return _linear(left, x) == _linear(right, x)


def verify(item: Item) -> list[str]:
    problems = []
    if not satisfies(item.equation, item.key):
        problems.append("answer key does not solve the equation")
    if len(set(item.choices)) != len(item.choices):
        problems.append("duplicate choices")
    good = {Fraction(c) for c in item.choices if satisfies(item.equation, c)}
    if len(good) != 1:
        problems.append("no correct choice" if not good else "more than one correct choice")
    return problems
