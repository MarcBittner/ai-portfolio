import re

_TOKEN = re.compile(r"[a-z0-9]+")
STOP = frozenset(
    "a an and are as at be been by can did do does for from had has have how i in is it its of on "
    "or that the their they this to was were what when where which who why will with you your if "
    "so than then there these those not no per time say said tell any about over into after".split()
)


def stem(t: str) -> str:
    for suf in ("ing", "es", "ed", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            return t[: -len(suf)]
    return t


def content_stems(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(text.lower()) if t not in STOP]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()
