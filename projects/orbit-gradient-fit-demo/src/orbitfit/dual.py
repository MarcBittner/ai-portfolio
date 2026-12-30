"""Forward-mode automatic differentiation: a value and its partial derivatives."""

import math


class Dual:
    __slots__ = ("v", "d")

    def __init__(self, v: float, d: tuple[float, ...]):
        self.v, self.d = v, d

    def __add__(self, o):
        if isinstance(o, Dual):
            return Dual(self.v + o.v, tuple([a + b for a, b in zip(self.d, o.d, strict=False)]))
        return Dual(self.v + o, self.d)

    __radd__ = __add__

    def __neg__(self):
        return Dual(-self.v, tuple([-a for a in self.d]))

    def __sub__(self, o):
        return self + (-o)

    def __rsub__(self, o):
        return (-self) + o

    def __mul__(self, o):
        if isinstance(o, Dual):
            v, w = self.v, o.v
            return Dual(v * w, tuple([a * w + v * b for a, b in zip(self.d, o.d, strict=False)]))
        return Dual(self.v * o, tuple([a * o for a in self.d]))

    __rmul__ = __mul__

    def __truediv__(self, o):
        return self * power(o, -1.0) if isinstance(o, Dual) else self * (1.0 / o)

    def __rtruediv__(self, o):
        return power(self, -1.0) * o


def value(x) -> float:
    return x.v if isinstance(x, Dual) else x


def grad(x, n: int) -> tuple[float, ...]:
    return x.d if isinstance(x, Dual) else (0.0,) * n


def _chain(x: Dual, v: float, slope: float) -> Dual:
    return Dual(v, tuple([slope * a for a in x.d]))


def power(x, p: float):
    if not isinstance(x, Dual):
        return x**p
    return _chain(x, x.v**p, p * x.v ** (p - 1))


def sqrt(x):
    if not isinstance(x, Dual):
        return math.sqrt(x)
    r = math.sqrt(x.v)
    return _chain(x, r, 0.5 / r)


def exp(x):
    if not isinstance(x, Dual):
        return math.exp(x)
    e = math.exp(x.v)
    return _chain(x, e, e)


def sigmoid(x):
    z = max(-60.0, min(60.0, value(x)))
    s = 1.0 / (1.0 + math.exp(-z))
    return _chain(x, s, s * (1.0 - s)) if isinstance(x, Dual) else s
