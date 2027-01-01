"""The check digit of a vehicle number, 49 CFR 565.15: https://www.law.cornell.edu/cfr/text/49/565.15"""

_VALUES = dict(zip("ABCDEFGH", range(1, 9), strict=True)) | dict(
    zip("JKLMNPR", (1, 2, 3, 4, 5, 7, 9), strict=True)
) | dict(zip("STUVWXYZ", range(2, 10), strict=True)) | {str(d): d for d in range(10)}
_WEIGHTS = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)

ALLOWED = "".join(sorted(_VALUES))


def check_digit(vin: str) -> str:
    rest = sum(_VALUES[c] * w for c, w in zip(vin, _WEIGHTS, strict=True) if w) % 11
    return "X" if rest == 10 else str(rest)


def is_valid(vin: str) -> bool:
    return len(vin) == 17 and all(c in _VALUES for c in vin) and vin[8] == check_digit(vin)


def same_weight(a: str, b: str) -> bool:
    """True when the sum cannot tell one character from the other."""
    return a in _VALUES and b in _VALUES and _VALUES[a] == _VALUES[b]
