import re

_STOP_WORDS = (
    "a an and are as at be by for from in into is it its of on or our that the their this to we with you your "
    "i my me can will would has have had been who what how when which not no every each any across over under "
    "than then them they so such also very more most new own role team work works working experience"
)
STOP = frozenset(_STOP_WORDS.split())
IRREGULAR = {"built": "build", "wrote": "write", "ran": "run", "held": "hold", "cut": "cut", "fell": "fall",
             "moved": "move", "reads": "read"}
WORD = re.compile(r"[a-z0-9][a-z0-9.\-+]*[a-z0-9]|[a-z0-9]")


def stem(w: str) -> str:
    w = IRREGULAR.get(w, w)
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: -len(suf)]
            break
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "ls":
        w = w[:-1]
    return w


def tokens(text: str) -> list[str]:
    return [stem(w.strip(".-+")) for w in WORD.findall(text.lower()) if w not in STOP]


def numbers(text: str) -> set[str]:
    return {m.rstrip(".").replace(",", "") for m in re.findall(r"\d[\d,]*(?:\.\d+)?%?", text)}
