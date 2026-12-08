"""Version arithmetic and manifest specs: exact (=), >=, ^, ~ and *."""

from __future__ import annotations


def vt(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def affected(introduced: str, fixed: str, version: str) -> bool:
    return vt(introduced) <= vt(version) < vt(fixed)


def is_exact(spec: str) -> bool:
    return spec.startswith("=")


def satisfies(spec: str, version: str) -> bool:
    if spec == "*":
        return True
    op, base = (spec[:2], spec[2:]) if spec.startswith(">=") else (spec[0], spec[1:])
    v, b = vt(version), vt(base)
    if op == "=":
        return v == b
    if op == ">=":
        return v >= b
    if op == "^":
        return v >= b and v[0] == b[0]
    if op == "~":
        return v >= b and v[:2] == b[:2]
    raise ValueError(f"unsupported spec {spec!r}")


def is_major_bump(old: str, new: str) -> bool:
    return vt(new)[0] > vt(old)[0]
