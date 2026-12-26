"""Splits a crew note into the pieces that matter: amounts, directions, names on the map, asset types."""

import re
from dataclasses import dataclass
from functools import lru_cache

from .network import Network
from .shapes import Anchor

UNITS = {"m": 1.0, "meter": 1.0, "metre": 1.0, "yard": 0.9144, "yd": 0.9144, "foot": 0.3048, "feet": 0.3048,
         "ft": 0.3048, "mile": 1609.344, "mi": 1609.344, "km": 1000.0, "kilometer": 1000.0, "kilometre": 1000.0,
         "klick": 1000.0}
COUNT = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen")
ONES = {w: i for i, w in enumerate(re.split(" ", COUNT))}
TENS = {w: 10 * i for i, w in enumerate(re.split(" ", "twenty thirty forty fifty sixty seventy eighty ninety"), 2)}
NTH = {w: i for i, w in enumerate(["first", "second", "third", "fourth", "fifth"], 1)} | {
    "1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "5th": 5, "next": 1}
SAME_KIND = {"pipe": "culvert", "crossing": "bridge", "pump": "pump station", "pumphouse": "pump station",
             "sluice": "gate", "floodgate": "gate", "gage": "gauge"}
NUMBER = r"\d+(?:,\d{3})*(?:\.\d+)?"
WORDNUM = "|".join([*ONES, *TENS, "hundred", "thousand"])
AMOUNT = re.compile(
    rf"(?<![\w.])((?:a |one )?quarter (?:of a )?|(?:a )?half (?:a )?|(?:a )?couple (?:of )?(?:hundred )?|"
    rf"{NUMBER}(?: hundred| thousand)?|(?:a (?=hundred|thousand))?(?:{WORDNUM})(?:[ -](?:and )?(?:{WORDNUM}))*|an? )"
    rf"[ -]?({'|'.join(sorted(UNITS, key=len, reverse=True))})(?:s|es)?(?!\w)")
COMPASS = r"north[ -]?east|north[ -]?west|south[ -]?east|south[ -]?west|north|south|east|west"
PLAIN = re.compile(rf"(?<!\w)({COMPASS}|upstream|downstream|upriver|downriver)(?!\w)")
STREAM = {"upriver": "upstream", "downriver": "downstream", "above": "upstream", "below": "downstream"}
_ANY_WAY = rf"(?:{COMPASS}|upstream|downstream|upriver|downriver|above|below)"
_ANY_SIDE = rf"(?:left|right|{COMPASS})"
_SPOKEN = rf"(?:{NUMBER}|(?:{WORDNUM})(?:[ -](?:{WORDNUM}))*)"
# What a crew leaves open: "left or right bank", "300 to 400 yards", "less than 300 yards".
OPEN = [
    ("side", re.compile(rf"(?<!\w){_ANY_SIDE}(?: bank| side)? or (?:the |on the )?{_ANY_SIDE} (?:bank|side)(?!\w)")),
    ("way", re.compile(rf"(?<!\w){_ANY_WAY} or {_ANY_WAY}(?!\w)")),
    ("amount", re.compile(rf"(?<![\w.])(?:{_SPOKEN}[ -]?(?:(?:{'|'.join(UNITS)})s? )?(?:or |to |- ?|– ?)|"
                          rf"between {_SPOKEN} (?:(?:{'|'.join(UNITS)})s? )?and |"
                          rf"(?:less than|more than|under|within|up to|at least|at most) (?:about )?)" + AMOUNT.pattern)),
]
LOOKING = r"(?:looking|facing) (?:upstream|upriver)"
FIX = re.compile(r"(?<!\w)(no,? wait|sorry|correction|scratch that|i mean|i meant|make that|no,)(?!\w)")
HERE = re.compile(r"(?<!\w)(me|here|us|the truck|my truck|my position|where i am|where we are)(?!\w)")
RELATION = {"of", "from", "past", "beyond", "before", "after"}
CLOSE = {"near", "by", "beside", "at"}
FILLER = {"the", "a", "an", "about", "around", "roughly", "approximately", "approx", "maybe", "say", "just", "or", "so",
          "up", "down", "to", "is", "its", "it", "it's", "there's", "there", "over", "that", "bit", "little",
          "right", "back", "and", "heading", "going", "go", "straight", "next", "close"}


@dataclass
class Piece:
    type: str  # amount, way, side, nth, kind, asset, line, here, relation, close, on, above, fix, not, open, word
    start: int
    end: int
    value: object = None
    quoted_to: int = 0  # where the crew's own correction of this piece ends


def number(text: str) -> float | None:
    text = text.strip().replace("-", " ")
    if re.match(r"(a |one )?quarter", text):
        return 0.25
    if re.match(r"(a )?half", text):
        return 0.5
    if "couple" in text:
        return 200.0 if "hundred" in text else 2.0
    if text in ("a", "an"):
        return 1.0
    total, part = 0.0, 0.0
    for w in text.split():
        if re.fullmatch(NUMBER, w):
            part += float(w.replace(",", ""))
        elif w in ONES or w in TENS:
            part += ONES.get(w, TENS.get(w, 0))
        elif w == "hundred":
            part = (part or 1) * 100
        elif w == "thousand":
            total, part = total + (part or 1) * 1000, 0.0
        elif w not in ("a", "and"):
            return None
    return total + part


def flat(text: str) -> str:
    """Lower case with typographic quotes made plain, and each character still in its old place."""
    low = "".join(c.lower() if len(c.lower()) == 1 else c for c in text)
    return low.replace("’", "'").replace("\n", " ").replace("\t", " ").replace("\u00a0", " ")


def _pattern(name: str) -> str:
    parts = [re.escape(w) for w in re.split(r"[\s-]+", name.lower()) if w]
    swap = {"road": "(?:road|rd)", "street": "(?:street|st)", "county": "(?:county|co)", "avenue": "(?:avenue|ave)",
            "station": "(?:station|stn)"}
    return r"[\s-]+".join(swap.get(p, p) for p in parts)


def spoken(n: int) -> str:
    for w, v in ONES.items():
        if v == n:
            return w
    for w, v in TENS.items():
        if v <= n < v + 10:
            return w if n == v else rf"{w}[ -]?{spoken(n - v)}"
    return str(n)


class Lexicon:
    """The names one map gives its things, and the ways a crew may say them."""

    def __init__(self, net: Network):
        found = []
        for asset_id, name, kind in zip(net.ids, net.names, net.kinds, strict=True):
            says = {_pattern(name)} | {_pattern(asset_id)}
            m = re.fullmatch(r"([A-Za-z]{1,4})[-_ ]?0*(\d{1,4})", asset_id)
            if m:
                said = spoken(int(m[2])) if int(m[2]) < 100 else m[2]
                digits = rf"(?:0*{m[2]}|{said})"
                words = {kind, *(w for w, k in SAME_KIND.items() if k == kind)}
                # "g one" is gate 1, "gone" is not.
                says |= {rf"{m[1].lower()}(?:[ -]?0*{m[2]}|[ -]{said})", rf"(?:{'|'.join(map(re.escape, words))})(?: number| no\.?)? {digits}"}
            found += [("asset", s, asset_id) for s in says]
        found += [("line", _pattern(name), name) for name in net.roads]
        water = [("line", _pattern(name), name) for name in net.waters]
        if net.river:
            water.append(("line", "(?:the )?river", net.river))
        for word in ("creek", "ditch", "brook", "canal"):
            named = [w for w in net.waters if word in w.lower()]
            if len(named) == 1:
                water.append(("line", f"the {word}", named[0]))
        self.names, self.water = (
            [(kind, re.compile(rf"(?<![\w-])(?:{p})(?!\w)"), value) for kind, p, value in sorted(f, key=lambda f: -len(f[1]))]
            for f in (found, water))
        side = rf"(?<!\w)(left|right|{COMPASS})(?:ern|-hand|hand)?"
        self.sides = [(re.compile(rf"{side} (?:bank|side) of (?:the )?(?:{p.removeprefix('the ')})(?!\w)"), name)
                      for _, p, name in water]
        self.sides += [(re.compile(rf"{side} bank(?!\w)"), None), (re.compile(r"(?<!\w)river[ -](left|right)(?!\w)"), None)]
        self.prefixes = sorted({m[1].lower() for i in net.ids if (m := re.fullmatch(r"([A-Za-z]{1,4})[-_ ]?\d+", i))})
        self.kinds = {k: k for k in net.kinds} | {w: k for w, k in SAME_KIND.items() if k in net.kinds}


@lru_cache(8)
def lexicon(net: Network) -> Lexicon:
    return Lexicon(net)


def pieces(net: Network, text: str) -> list[Piece]:
    lex, low = lexicon(net), flat(text)
    out: list[Piece] = []
    chars = list(low)

    def take(type_, m, value):
        out.append(Piece(type_, m.start(), m.end(), value))
        chars[m.start():m.end()] = "\x00" * (m.end() - m.start())

    def scan(pattern, type_, value):
        for m in list(pattern.finditer("".join(chars))):
            got = value(m)
            if got is not None:
                take(type_, m, got)

    for kind, pattern, value in lex.names:
        scan(pattern, kind, lambda m, v=value: v)
    for sort, pattern in OPEN:
        scan(pattern, "open", lambda m, s=sort: s)
    other = {"left": "right", "right": "left"}
    for pattern, water in lex.sides:  # banks are named looking downstream, so a crew that looks upstream means the other one
        for form in (rf"{pattern.pattern},? (?:when |if )?{LOOKING}(?!\w)", rf"(?<!\w){LOOKING},? (?:it's |it is )?(?:on )?(?:the )?{pattern.pattern}"):
            scan(re.compile(form), "side", lambda m, w=water: (other[m[1]], w or net.river) if m[1] in other else None)
        scan(pattern, "side", lambda m, w=water: (re.sub("[ -]", "", m[1]), w or net.river))
    scan(re.compile(rf"(?<!\w){LOOKING}(?!\w)"), "word", lambda m: "looking")
    for kind, pattern, value in lex.water:
        scan(pattern, kind, lambda m, v=value: v)
    if lex.prefixes:
        scan(re.compile(rf"(?<![\w-])(?:{'|'.join(lex.prefixes)})-?\d+(?!\w)"), "asset", lambda m: "")
    scan(FIX, "fix", lambda m: m[1])
    scan(AMOUNT, "amount", lambda m: None if number(m[1]) is None else number(m[1]) * UNITS[m[2]])
    scan(HERE, "here", lambda m: True)
    scan(PLAIN, "way", lambda m: STREAM.get(m[1], re.sub("[ -]", "", m[1])))
    for word in sorted(lex.kinds, key=len, reverse=True):
        scan(re.compile(rf"(?<!\w){re.escape(word)}s?(?!\w)"), "kind", lambda m, w=word: lex.kinds[w])
    for m in re.finditer(r"[\w']+", "".join(chars)):
        w = m[0]
        if w in NTH and not (w == "next" and re.match(r"\s+to\b", low[m.end():])):
            out.append(Piece("nth", m.start(), m.end(), NTH[w]))
        elif w in STREAM:
            out.append(Piece("above", m.start(), m.end(), STREAM[w]))
        elif w in RELATION:
            out.append(Piece("relation", m.start(), m.end(), w))
        elif w in CLOSE or (w in ("next", "close") and re.match(r"\s+to\b", low[m.end():])):
            out.append(Piece("close", m.start(), m.end(), w))
        elif w in ("on", "along", "off"):
            out.append(Piece("on", m.start(), m.end(), w))
        elif w in ("not", "isn't", "never"):
            out.append(Piece("not", m.start(), m.end(), w))
        elif w not in FILLER:
            out.append(Piece("word", m.start(), m.end(), w))
    return sorted(out, key=lambda p: p.start)


def anchor(net: Network, p: Piece) -> Anchor:
    if p.type == "here":
        return Anchor(name="the phone", phone=True)
    if p.type == "line":
        return Anchor(name=p.value, line=p.value)
    if p.type == "kind":
        ids = [i for i, k in zip(net.ids, net.kinds, strict=True) if k == p.value]
        return Anchor(name=f"any {p.value}", ids=ids)
    return Anchor(name=net.names[net.index(p.value)] if p.value else "an asset not on this map",
                  ids=[p.value] if p.value else [])
