import math


def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def norm(a): return math.sqrt(dot(a, a))


def unit(a):
    n = norm(a)
    return mul(a, 1 / n) if n > 1e-12 else (0.0, 0.0, 0.0)


def ray(origin, direction, tri):
    """Distance along the ray to the triangle, or None."""
    a, b, c = tri
    e1, e2 = sub(b, a), sub(c, a)
    h = cross(direction, e2)
    det = dot(e1, h)
    if abs(det) < 1e-12:
        return None
    s = sub(origin, a)
    u = dot(s, h) / det
    if u < -1e-7 or u > 1 + 1e-7:
        return None
    q = cross(s, e1)
    v = dot(direction, q) / det
    if v < -1e-7 or u + v > 1 + 1e-7:
        return None
    t = dot(e2, q) / det
    return t if t > 1e-4 else None
