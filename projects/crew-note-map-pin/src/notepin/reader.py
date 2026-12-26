"""Reads a crew note with fixed rules: which facts it states, in which words."""

import re

from .network import Network
from .shapes import Clause, Reading
from .words import Piece, anchor, flat, pieces

NEAR, ON_WATER = 150.0, 60.0
ANCHORS = ("asset", "line", "here", "kind")
NOT = r"(?:not|isn't|no|never|no longer|nothing|un)\W+(?:\w+\W+)?"
STATUS = [
    ("washed out", r"wash(?:ed)?[ -]?out|washing out|undermined|collapsed|gone"),
    ("water over the road",
     (r"(?:water|river|creek)(?:'s| is)? (?:\w+ )?(?:over|across|on) (?:\w+ ){0,3}(?:road|deck|bridge)|"
      r"overtopp\w+|under ?water|flooded|flooding")),
    ("blocked", r"block(?:ed|age)|plugged|clogged|debris|jammed|choked|silted|stuck"),
    ("no power", r"no power|lost power|power(?:'s| is) out|tripped|not running|won't start|stopped"),
    ("damaged", r"damag\w+|crack\w*|leak\w*|broken|bent|scour\w*|eroded|sinkhole"),
    ("working", r"clear|open|running|fine|ok|okay|working|good|holding"),
]


def status(text: str) -> str:
    low = flat(text)
    for name, pattern in STATUS:
        for m in re.finditer(rf"(?<!\w)(?:{pattern})(?!\w)", low):
            if not re.search(rf"(?<!\w){NOT}$", low[: m.start()]):
                return name
    return "not stated"


def slot(c: Clause) -> str:
    """Two clauses in one slot cannot both be meant."""
    return {"ordinal": "distance"}.get(c.kind, c.kind)


def _swap(ps: list[Piece]) -> list[Piece]:
    """"North, sorry, south": the second word of the same sort replaces the first."""
    out: list[Piece] = []
    for k, p in enumerate(ps):
        after = ps[k + 1].type if k + 1 < len(ps) else ""
        if out and out[-1].type == "fix" and p.type in ("way", "side", "amount") and after not in (
                "relation", "way", "above", "on", *ANCHORS):
            old = next((o for o in reversed(out) if o.type == p.type), None)
            if old:  # "400 yards upstream of the bridge, sorry, downstream"
                old.value, old.quoted_to = p.value, p.end
                out.pop()
                continue
        if len(out) >= 2 and out[-1].type == "fix" and out[-2].type == p.type and p.type != "word":
            out[-2:] = [p]
        elif len(out) >= 2 and p.type == "fix" and out[-1].type == "fix":
            continue
        else:
            out.append(p)
    return out


class _Reader:
    def __init__(self, net: Network, text: str):
        self.net, self.text = net, text
        self.ps = _swap(pieces(net, text))
        left_open = [p for p in self.ps if p.type == "open"]
        self.vague: list[Piece] = []  # the places that only an open direction points at
        for p in left_open:
            k = self.ps.index(p)
            rest = self.ps[k + 1 :]
            if p.value == "way":
                self.vague += next(([q] for q in rest[:2] if q.type in ANCHORS), [])
            if p.value == "way" and rest and rest[0].type in ANCHORS:
                self.ps[k] = Piece("relation", p.start, p.end, "of")  # "300 yards above or below the bridge"
            else:
                self.ps.pop(k)
        self.used: set[int] = set()
        self.found: list[tuple[int, Clause]] = []
        self.ignored = [f"“{text[p.start : p.end]}”: the note leaves this open" for p in left_open]

    def quote(self, i: int, j: int) -> str:
        return self.text[self.ps[i].start : max(max(p.quoted_to, p.end) for p in self.ps[i : j + 1])][:200]

    def type(self, i: int) -> str:
        return self.ps[i].type if 0 <= i < len(self.ps) and i not in self.used else ""

    def denied(self, i: int) -> bool:
        return any(0 <= k < len(self.ps) and self.ps[k].type == "not" for k in (i - 1, i - 2)
                   if k == i - 1 or self.type(i - 1) in ("on", "relation", "close"))

    def add(self, i: int, j: int, *clauses: Clause) -> None:
        said = self.quote(i, j)
        self.used |= set(range(i, j + 1))
        if self.denied(i):
            self.ignored.append(f"“{said}”: the note says it is not that")
            return
        self.found += [(i, c.model_copy(update={"quote": said})) for c in clauses]

    def target(self, k: int) -> int | None:
        """The anchor after an optional "of", "from" or "past"."""
        if self.type(k) == "relation":
            k += 1
        return k if self.type(k) in ANCHORS else None

    def measured(self, i: int, j: int, metres, way, at: int) -> None:
        a = anchor(self.net, self.ps[at])
        clauses = []
        if metres is not None:
            clauses.append(Clause(kind="distance", metres=metres, anchor=a,
                                  way=way if way in ("upstream", "downstream") else None))
        if way:
            clauses.append(Clause(kind="direction", way=way, anchor=a))
        self.add(i, j, *clauses)

    def trailing(self, i: int, at: int) -> None:
        """"Above the bridge, about 600 yards": the amount comes last."""
        last = self.type(at + 1) == "amount" and self.type(at + 2) not in ("way", "above", "relation")
        self.measured(i, at + last, self.ps[at + 1].value if last else None, self.ps[i].value, at)

    def run(self) -> Reading:
        ps = self.ps
        for i in range(len(ps)):  # "second culvert north of the bridge"
            if self.type(i) == "nth" and self.type(i + 1) == "kind":
                k = i + 2
                if self.type(k) == "on" and self.type(k + 1) == "line":
                    k += 2
                if self.type(k) in ("way", "above") and (at := self.target(k + 1)) is not None:
                    self.count(i, at, k)
        for i in range(len(ps)):  # "from the bridge go north 300 yards"
            if self.type(i) == "relation" and ps[i].value == "from" and self.type(i + 1) in ANCHORS:
                two = [self.type(i + 2), self.type(i + 3)]
                if sorted(two) == ["amount", "way"]:
                    a, w = (i + 2, i + 3) if two[0] == "amount" else (i + 3, i + 2)
                    self.measured(i, i + 3, ps[a].value, ps[w].value, i + 1)
        for i in range(len(ps)):  # "300 yards north of the bridge"
            if self.type(i) != "amount":
                continue
            k, way = i + 1, None
            if self.type(k) in ("way", "above"):
                way, k = ps[k].value, k + 1
            if self.type(k) == "on" and self.type(k + 1) == "line" and self.type(k + 2) == "relation":
                road = ps[k + 1].value
                if road in self.net.roads and (at := self.target(k + 2)) is not None:
                    self.found.append((k, Clause(kind="road", line=road, quote=self.quote(k, k + 1))))
                    self.measured(i, at, ps[i].value, way, at)
                continue
            if (way or self.type(k) == "relation") and (at := self.target(k)) is not None:
                self.measured(i, at, ps[i].value, way, at)
        for i in range(len(ps)):  # "north of the bridge", "below the bridge"
            if self.type(i) == "way" and self.type(i + 1) == "relation" and (at := self.target(i + 1)) is not None:
                self.trailing(i, at)
            elif self.type(i) == "above" and self.type(i + 1) in ANCHORS:
                self.trailing(i, i + 1)
        for i in range(len(ps)):
            if self.type(i) == "side" and ps[i].value[1]:
                self.add(i, i, Clause(kind="bank", side=ps[i].value[0], line=ps[i].value[1]))
            elif self.type(i) == "close" and self.type(i + 1) in ("line", "asset") and ps[i + 1].value and (
                    ps[i + 1].type == "line" or any(self.type(k) == "kind" for k in range(len(ps)))):
                self.add(i, i + 1, Clause(kind="near", metres=NEAR, anchor=anchor(self.net, ps[i + 1])))
        self.used |= {i for i, p in enumerate(ps) if any(p is q for q in self.vague)}
        for i in range(len(ps)):
            start = i - 1 if self.type(i - 1) == "on" else i
            if self.type(i) == "line" and ps[i].value in self.net.roads:
                self.add(start, i, Clause(kind="road", line=ps[i].value))
            elif self.type(i) == "line" and start < i:
                self.add(start, i, Clause(kind="near", metres=ON_WATER, anchor=anchor(self.net, ps[i])))
            elif self.type(i) == "asset":
                self.add(i, i, Clause(kind="marker", ids=[ps[i].value] if ps[i].value else []))
        for i in range(len(ps)):
            if self.type(i) == "kind" and self.type(i - 1) != "relation":
                self.add(i, i, Clause(kind="type", word=ps[i].value))
        return Reading(status=status(self.text), clauses=self.settle(), ignored=self.ignored[:16])

    def count(self, i: int, at: int, k: int) -> None:
        if self.type(i + 2) == "on" and self.ps[i + 3].value in self.net.roads:
            self.found.append((i + 2, Clause(kind="road", line=self.ps[i + 3].value, quote=self.quote(i + 2, i + 3))))
        word = self.ps[i + 1].value
        said = Clause(kind="ordinal", n=self.ps[i].value, way=self.ps[k].value, word=word, anchor=anchor(self.net, self.ps[at]))
        self.add(i, at, said, Clause(kind="type", word=word))

    def settle(self) -> list[Clause]:
        """After "sorry" or "scratch that", a later fact replaces an earlier one of the same sort. Repeats are merged."""
        turns = [i for i, p in enumerate(self.ps) if p.type == "fix"]
        self.found.sort(key=lambda f: f[0])
        keep: list[Clause] = []
        for at, c in self.found:
            later = [t for t in turns if t > at]
            if later and any(b > later[0] and slot(d) == slot(c) for b, d in self.found):
                self.ignored.append(f"“{c.quote}”: corrected later in the note")
            elif not any(c.model_dump(exclude={"quote"}) == d.model_dump(exclude={"quote"}) for d in keep):
                keep.append(c)
        return keep[:16]


def read(net: Network, text: str) -> Reading:
    return _Reader(net, text).run()
