import re

_TOKEN = re.compile(r"[a-z0-9]+")
_SENT = re.compile(r"(?<=[.!?])\s+")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
_STOP_WORDS = (
    "a an and are as at be by can do does for from how i in is it its my of on or that the "
    "their they this to was what when where which who why will with you your if so than then "
    "there these those been has have had not no per me us we please tell get much many long "
    "should about after before into over under")
STOP = frozenset(_STOP_WORDS.split())


def stem(t: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(t) > 4 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def tokens(text: str) -> list[str]:
    return [stem(t) for t in _TOKEN.findall(text.lower()) if t not in STOP]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text.strip()) if s.strip()]
