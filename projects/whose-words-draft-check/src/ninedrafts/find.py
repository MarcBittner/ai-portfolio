"""Finds a quotation in the whole show, by aligned words. The agent's own link is never used."""

import difflib
from dataclasses import dataclass, field

from ninedrafts import words

SHORT = 3
REACH = 80


@dataclass
class Occurrence:
    lines: list
    speakers: set
    problem: str | None = None
    question: str = ""


@dataclass
class Hit:
    occurrences: list = field(default_factory=list)
    problem: str | None = None
    nearest: int | None = None

    @property
    def found(self):
        return any(o.problem is None for o in self.occurrences)

    @property
    def speakers(self):
        return set().union(*[o.speakers for o in self.occurrences if o.problem is None]) if self.found else set()


def stream(lines):
    return [(word, line) for line in lines for word in words.words(line.text)]


def fragments(quote):
    marked = quote.replace("[...]", "…").replace("...", "…")
    return [f for f in (words.tokens(part) for part in marked.split("…")) if f]


def _hides(gap):
    return any(words.is_negator(w.text) or w.text in words.CONDITIONS or words.is_number(w.text) for w, _ in gap)


def _cut(flow, first, last):
    """The quotation leaves out a "not" or an "if" that stands in the same sentence."""
    i = first - 1
    while i >= 0 and not flow[i][0].stop_after and flow[i][0].text not in {"but", "and"}:
        if words.is_negator(flow[i][0].text) or flow[i][0].text in words.CONDITIONS:
            return True
        i -= 1
    i = last
    while i + 1 < len(flow) and not flow[i][0].stop_after:
        i += 1
        if flow[i][0].text in words.CONDITIONS:
            return True
    return False


def _question_before(flow, first):
    """The question another person asked just before these words."""
    i = first - 1
    speaker = flow[first][1].speaker
    for _ in range(40):
        if i < 0:
            return ""
        word, line = flow[i]
        if word.asks and line.speaker != speaker:
            j = i
            while j > 0 and not flow[j - 1][0].stop_after:
                j -= 1
            return " ".join(w.text for w, _ in flow[j: i + 1])
        i -= 1
    return ""


def _occurrences(flow, texts, parts):
    found = []
    for start in words.run(texts, parts[0]):
        spans = [(start, start + len(parts[0]) - 1)]
        hidden = False
        for part in parts[1:]:
            after = spans[-1][1] + 1
            later = words.run(texts[after: after + REACH + len(part)], part)
            if not later:
                break
            at = after + later[0]
            gap = flow[after:at]
            hidden |= _hides(gap) or len({line.speaker for _, line in flow[after - 1: at + 1]}) > 1
            spans.append((at, at + len(part) - 1))
        if len(spans) < len(parts):
            continue
        first, last = spans[0][0], spans[-1][1]
        picked = [i for a, b in spans for i in range(a, b + 1)]
        speakers = {flow[i][1].speaker for i in picked}
        lines = sorted({flow[i][1].id for i in picked})
        occurrence = Occurrence(lines, speakers)
        if hidden:
            occurrence.problem = "ellipsis_hides"
        elif len(speakers) > 1:
            occurrence.problem = "two_speakers"
        elif _cut(flow, first, last):
            occurrence.problem = "cut_from_no"
        elif len(picked) <= SHORT:
            occurrence.question = _question_before(flow, first)
            whole = (first == 0 or flow[first - 1][0].stop_after) and flow[last][0].stop_after
            if not (whole and occurrence.question):
                occurrence.problem = "too_short"
        found.append(occurrence)
    return found


def _skipped(texts, part):
    """The words are all there in order, with up to three left out."""
    for start, text in enumerate(texts):
        if text != part[0]:
            continue
        at = start
        for wanted in part[1:]:
            window = texts[at + 1: at + 5]
            if wanted not in window:
                break
            at += 1 + window.index(wanted)
        else:
            if len(part) >= 4 and 0 < at - start + 1 - len(part) <= 3:
                return True
    return False


def _joined(texts, part, pieces=0):
    """The quotation is made of stretches that stand in the show, but not together."""
    if not part:
        return pieces > 1
    for size in range(len(part), 1, -1):
        if words.run(texts, part[:size]):
            return pieces < 3 and _joined(texts, part[size:], pieces + 1)
    return False


def nearest(lines, part):
    def score(line):
        have = words.tokens(line.text)
        return difflib.SequenceMatcher(None, have, part, autojunk=False).ratio()

    return max(lines, key=score).id if lines else None


def find_quote(show, quote):
    parts = fragments(quote)
    if not parts:
        return Hit(problem="nobody_said")
    flow = stream(show.lines)
    texts = [word.text for word, _ in flow]
    hit = Hit(_occurrences(flow, texts, parts))
    if hit.found:
        return hit
    every = [t for p in parts for t in p]
    hit.nearest = nearest(show.lines, every)
    if hit.occurrences:
        hit.problem = hit.occurrences[0].problem
    elif len(parts) == 1 and _skipped(texts, parts[0]):
        hit.problem = "word_left_out"
    elif len(every) >= 6 and all(_joined(texts, p) or words.run(texts, p) for p in parts):
        hit.problem = "joined"
    else:
        hit.problem = "nobody_said"
    return hit
