"""Debian version ordering (deb-version(7)). String comparison gets patch releases wrong."""

import re


def _order(char: str) -> int:
    if char == "~":
        return -1
    if not char or char.isdigit():
        return 0
    return ord(char) if char.isalpha() else ord(char) + 256


def _part(a: str, b: str) -> int:
    while a or b:
        text_a, text_b = re.match(r"\D*", a).group(), re.match(r"\D*", b).group()
        for i in range(max(len(text_a), len(text_b))):
            x, y = _order(text_a[i : i + 1]), _order(text_b[i : i + 1])
            if x != y:
                return -1 if x < y else 1
        a, b = a[len(text_a) :], b[len(text_b) :]
        num_a, num_b = re.match(r"\d*", a).group(), re.match(r"\d*", b).group()
        # Compared as digit strings: int() refuses very long ones.
        x, y = ((len(n.lstrip("0")), n.lstrip("0")) for n in (num_a, num_b))
        if x != y:
            return -1 if x < y else 1
        a, b = a[len(num_a) :], b[len(num_b) :]
    return 0


def _split(version: str) -> tuple[int, str, str]:
    epoch, colon, rest = version.partition(":")
    if not colon or not epoch.isdigit():
        epoch, rest = "0", version
    upstream, dash, revision = rest.rpartition("-")
    return (int(epoch), upstream, revision) if dash else (int(epoch), rest, "")


def compare(a: str, b: str) -> int:
    ea, ua, ra = _split(a)
    eb, ub, rb = _split(b)
    if ea != eb:
        return -1 if ea < eb else 1
    return _part(ua, ub) or _part(ra, rb)
