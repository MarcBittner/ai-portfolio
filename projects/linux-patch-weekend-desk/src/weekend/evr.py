"""RPM version comparison, the same order rpm itself uses (rpmvercmp)."""
import re
from functools import cmp_to_key, lru_cache

_TOKEN = re.compile(r"\d+|[a-zA-Z]+|~|\^")


def vercmp(a: str, b: str) -> int:
    if a == b:
        return 0
    x, y = _TOKEN.findall(a), _TOKEN.findall(b)
    for i in range(max(len(x), len(y))):
        p = x[i] if i < len(x) else None
        q = y[i] if i < len(y) else None
        if p == q:
            continue
        # "~" sorts before the end of the string, "^" just after it.
        if p == "~" or q == "~":
            return -1 if p == "~" else 1
        if p == "^" or q == "^":
            if p == "^":
                return 1 if q is None else -1
            return -1 if p is None else 1
        if p is None or q is None:
            return -1 if p is None else 1
        if p.isdigit() and q.isdigit():
            if int(p) != int(q):
                return -1 if int(p) < int(q) else 1
            continue
        if p.isdigit() != q.isdigit():
            return 1 if p.isdigit() else -1
        return -1 if p < q else 1
    return 0


def split_evr(evr: str) -> tuple[str, str, str]:
    epoch, _, rest = evr.rpartition(":")
    version, _, release = rest.partition("-")
    return epoch or "0", version, release


@lru_cache(20_000)
def cmp_evr(a: str, b: str) -> int:
    for p, q in zip(split_evr(a), split_evr(b), strict=True):
        c = vercmp(p, q)
        if c:
            return c
    return 0


evr_key = cmp_to_key(cmp_evr)


@lru_cache(20_000)
def dist(evr: str) -> str:
    """The minor release a build belongs to, for example el9_4."""
    m = re.search(r"\.(el\d+(?:_\d+)?)", evr)
    return m[1] if m else ""


def plain(evr: str) -> str:
    """Drop a zero epoch, the way people write versions."""
    return evr.removeprefix("0:")
