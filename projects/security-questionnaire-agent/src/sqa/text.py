import re

_TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
_SENT = re.compile(r"(?<=[.!?])\s+")

STOP = frozenset("""a an and are as at be by can could do does did for from how i if in is it its of on or
that the their they this to was were what when where which who why will with you your we our us
has have had not no per than then there these those would should may whether any""".split())

FILLER = frozenset("""often frequently soon quickly long much many provide describe please perform run operate
hold maintain offer carry give list tell via also each every about regarding company organization
organisation vendor service services customer customers staff""".split())

SYN = {
    "mandatory": "required", "require": "required", "two": "multi", "outside": "third",
    "independent": "third", "geographically": "region", "geographic": "region",
    "location": "region", "regions": "region", "screened": "background", "screening": "background",
    "breach": "incident", "alerts": "events", "leaves": "departing", "leave": "departing",
    "recertified": "recertify", "recertification": "recertify", "rights": "access",
    "assess": "review", "assessed": "review", "assessment": "review",
}


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def stem(t: str) -> str:
    t = SYN.get(t, t)
    for suf in ("ations", "ation", "ions", "ion", "ings", "ing", "ed", "es", "s"):
        if t.endswith(suf) and len(t) - len(suf) >= 4:
            t = t[: -len(suf)]
            break
    return SYN.get(t, t)


def content_stems(text: str) -> list[str]:
    return [stem(t) for t in tokens(text) if t not in STOP and t not in FILLER]


def sentence_spans(text: str) -> list[tuple[int, int]]:
    spans, pos = [], 0
    for part in _SENT.split(text):
        start = text.index(part, pos)
        spans.append((start, start + len(part)))
        pos = start + len(part)
    return [s for s in spans if text[s[0]:s[1]].strip()]
