"""Find what still leads back to the client in a workflow that another team wants to use."""

import re
from dataclasses import dataclass

from . import numbers
from .market import ENOUGH, Company, clues, fits, smallest_change
from .sheet import Client

RUN = 8  # words in a row that count as a copy of a source
INPUT = re.compile(r"\{\{\s*([\w ]{1,60}?)\s*\}\}")
INPUTS_HEAD = re.compile(r"^## Inputs[ \t]*$", re.M)
# Words that also stand in many other names; alone they point at nobody.
COMMON = set("""project team company group holdings partners the and of for co inc llc corp bank union credit pets pet
supply foods food brewing brewery retail stores store garden outdoor national regional american first united general
services industrial north south east west""".split())


@dataclass(frozen=True)
class Finding:
    kind: str
    text: str
    start: int
    why: str
    sure: bool = True
    becomes: str = ""  # name of the input that takes its place
    about: str = ""

    @property
    def key(self) -> str:
        return f"{self.kind}:{self.start}:{self.text}"

    @property
    def keep_key(self) -> str:
        return f"{self.kind}:{self.text.lower()}"

    @property
    def end(self) -> int:
        return self.start + len(self.text)


@dataclass
class Scan:
    findings: list[Finding]
    fits: int | None  # companies the description fits; None when it describes nobody
    described: dict
    names: list[str]
    change: set
    after: int


def _name_patterns(client: Client):
    groups = [([client.name, *client.aliases], "client_name", "the client"),
              (client.codes, "project_name", "the project"),
              (client.people, "contact_name", "who receives the result")]
    for names, becomes, about in groups:
        for name in names:
            words = re.findall(r"[A-Za-z0-9&]+", name)
            yield r"[\s_-]*".join(map(re.escape, words)), becomes, about
            if len(words) > 1:
                for w in words:
                    if len(w) >= 4 and w.lower() not in COMMON:
                        yield re.escape(w), becomes, about


def _names(text: str, client: Client) -> list[Finding]:
    out = []
    for pattern, becomes, about in _name_patterns(client):
        if pattern:
            for m in re.finditer(rf"(?<![A-Za-z0-9])(?:{pattern})(?![A-Za-z0-9])", text, re.I):
                out.append(Finding("name", m[0], m.start(), f"This names {about}.", True, becomes, about))
    return out


def _figures(text: str, client: Client) -> list[Finding]:
    out = []
    derived = numbers.worked_out(client.facts)
    for f in numbers.read(text):
        fact = next(((n, x) for n, x in client.facts
                     if numbers.same_kind(f.kind, x.kind) and numbers.rounds_to(x.value, f)), None)
        if fact and f.digits >= 2:
            sure = f.digits >= 3
            why = f"This is the client's {fact[0]}, {fact[1].text}." if sure else \
                f"This could be the client's {fact[0]}, {fact[1].text}, rounded."
            out.append(Finding("number", f.text, f.start, why, sure, numbers.slug(fact[0]), fact[0]))
            continue
        # Two digits fit too many pairs by chance.
        how = next((d for d in derived if f.digits >= 3 and numbers.same_kind(f.kind, d[2])
                    and numbers.rounds_to(d[3], f)), None)
        if how:
            out.append(Finding("derived", f.text, f.start, f"This can be worked out from client figures: {how[0]}.",
                               True, how[1], how[0]))
    return out


def _copies(text: str, client: Client) -> list[Finding]:
    words = [(m[0].lower(), m.start(), m.end()) for m in re.finditer(r"[A-Za-z0-9']+", text)]
    out = []
    for n, source in enumerate(client.sources, 1):
        s = [w.lower() for w in re.findall(r"[A-Za-z0-9']+", source)]
        runs = {tuple(s[i:i + RUN]) for i in range(len(s) - RUN + 1)}
        i = 0
        while i + RUN <= len(words):
            j = i
            while j + RUN <= len(words) and tuple(w[0] for w in words[j:j + RUN]) in runs:
                j += 1
            if j > i:
                last = j + RUN - 2
                start, end = words[i][1], words[last][2]
                out.append(Finding("source", text[start:end], start,
                                   f"{last - i + 1} words in a row come from a restricted source.", True,
                                   f"own_research_{n}" if n > 1 else "own_research",
                                   "what this client's own research says here"))
                i = last + 1
            else:
                i += 1
    return out


def _inputs(text: str) -> list[Finding]:
    head = INPUTS_HEAD.search(text)
    body, listed = (text[:head.start()], text[head.end():]) if head else (text, "")
    used = {m[1]: m for m in reversed(list(INPUT.finditer(body)))}
    declared = {m[1]: m for m in INPUT.finditer(listed)}
    out = [Finding("undeclared", m[0], m.start(), "The text uses this input, but the list does not explain it.")
           for name, m in used.items() if name not in declared]
    out += [Finding("unused", m[0], head.end() + m.start(), "The list has this input, but the text does not use it.")
            for name, m in declared.items() if name not in used]
    return out


def _apart(findings: list[Finding]) -> list[Finding]:
    """Of findings that overlap, keep the longest of the earliest kind."""
    out: list[Finding] = []
    for f in sorted(findings, key=lambda f: -len(f.text)):
        if all(f.end <= o.start or f.start >= o.end for o in out):
            out.append(f)
    return out


def scan(text: str, client: Client, market: list[Company], hints: list[tuple[str, str]] = (),
         enough: int = ENOUGH) -> Scan:
    # An input is safe whatever its name; blank it out but keep every position.
    seen = INPUT.sub(lambda m: "\x00" * len(m[0]), text)
    copies = _copies(seen, client)
    names = _apart(_names(seen, client))
    figures = _figures(seen, client)

    def free(start, end, others):
        return all(end <= o.start or start >= o.end for o in others)

    figures = [f for f in figures if free(f.start, f.end, names)]
    sure = [f for f in figures if f.sure]
    marks = [c for c in clues(seen) if free(c.start, c.start + len(c.text), [*names, *sure, *copies])]
    # A rounded size is judged by how many companies it fits, not on its own.
    sizes = [Finding("", c.text, c.start, "") for c in marks if c.what == "size"]
    figures = sure + [f for f in figures if not f.sure and free(f.start, f.end, sizes)]

    described = {c.what: c.value for c in reversed(marks)}
    found = [*names, *[f for f in figures if free(f.start, f.end, copies)], *copies, *_inputs(text)]
    n, change, after, who = None, set(), 0, []
    if described and market:
        who = fits(described, market)
        n = len(who)
        if n < enough:
            change, after = smallest_change(described, market, enough)
            label = "No company fits" if not n else "1 company fits" if n == 1 else f"{n} companies fit"
            found += [Finding("profile", c.text, c.start, f"{label} all these words together.") for c in marks]
    for phrase, why in hints:
        at = seen.find(phrase)
        if phrase and at >= 0 and free(at, at + len(phrase), found):
            found.append(Finding("hint", phrase, at, why, False))
    return Scan(sorted(found, key=lambda f: f.start), n, described, [c.name for c in who[:8]], change, after)
