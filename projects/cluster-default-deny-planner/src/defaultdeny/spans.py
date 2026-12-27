"""Sets of whole numbers kept as sorted, separate ranges: ports and IPv4 addresses."""
from ipaddress import IPv4Address, IPv4Network

Spans = tuple[tuple[int, int], ...]


def spans(pairs) -> Spans:
    out: list[tuple[int, int]] = []
    for lo, hi in sorted(pairs):
        if out and lo <= out[-1][1] + 1:
            out[-1] = (out[-1][0], max(hi, out[-1][1]))
        else:
            out.append((lo, hi))
    return tuple(out)


def both(a: Spans, b: Spans) -> Spans:
    out, i, j = [], 0, 0
    while i < len(a) and j < len(b):
        lo, hi = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if lo <= hi:
            out.append((lo, hi))
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return tuple(out)


def outside(a: Spans, low: int, high: int) -> Spans:
    out, at = [], low
    for lo, hi in a:
        if lo > at:
            out.append((at, lo - 1))
        at = hi + 1
    return (*out, (at, high)) if at <= high else tuple(out)


def minus(a: Spans, b: Spans) -> Spans:
    return both(a, outside(b, 0, 2**32 - 1))


def size(a: Spans) -> int:
    return sum(hi - lo + 1 for lo, hi in a)


EVERY_PORT: Spans = ((0, 65535),)
EVERY_ADDRESS: Spans = ((0, 2**32 - 1),)


def address(text: str) -> tuple[int, int]:
    """One address, a network, or a first-last pair. Raises ValueError for anything else."""
    if "/" in text:
        n = IPv4Network(text, strict=False)
        return int(n[0]), int(n[-1])
    lo, _, hi = text.partition("-")
    pair = int(IPv4Address(lo)), int(IPv4Address(hi or lo))
    if pair[0] > pair[1]:
        raise ValueError(text)
    return pair


def port(text: str) -> tuple[int, int]:
    lo, _, hi = text.partition("-")
    if not all(x.isascii() and x.isdigit() and len(x) < 6 for x in (lo, hi or lo)):
        raise ValueError(text)
    pair = int(lo), int(hi or lo)
    if pair[0] > pair[1] or pair[1] > 65535:
        raise ValueError(text)
    return pair


def say_ports(a: Spans) -> str:
    return ", ".join(str(lo) if lo == hi else f"{lo}-{hi}" for lo, hi in a)


def say_addresses(a: Spans) -> str:
    said = []
    for lo, hi in a:
        n = hi - lo + 1
        if n & (n - 1) == 0 and lo % n == 0:
            said.append(str(IPv4Address(lo)) + ("" if n == 1 else f"/{33 - n.bit_length()}"))
        else:
            said.append(f"{IPv4Address(lo)}-{IPv4Address(hi)}")
    return ", ".join(said)
