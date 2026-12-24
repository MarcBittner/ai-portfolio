"""Find what still leads back to the client in a workflow that another team wants to use."""

import re
from dataclasses import dataclass

from . import numbers
from .market import ENOUGH, Company, clues, fits, smallest_change
from .sheet import RUN, Client, fold, words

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
            yield _loose(name), becomes, about
            parts = re.split(r"[\s_-]+", name)
            for w in parts if len(parts) > 1 else ():
                letters = re.sub(r"[\W_]", "", w)
                if len(letters) >= 4 and letters.lower() not in COMMON:
                    yield _loose(w), becomes, about


def _loose(name: str) -> str:
    """The name with any few marks or spaces between its words: Quillmark-Pets, A.B. Hollin, O'Brien."""
    return r"[\W_]{0,3}".join(re.escape(w) for w in re.findall(r"[^\W_]+|&", fold(name)))


def _names(text: str, client: Client) -> list[Finding]:
    out, plain = [], fold(text)
    for pattern, becomes, about in _name_patterns(client):
        if pattern:
            for m in re.finditer(rf"(?<![^\W_])(?:{pattern})(?![^\W_])", plain, re.I):
                as_written = text[m.start():m.end()]
                out.append(Finding("name", as_written, m.start(), f"This names {about}.", True, becomes, about))
    return out


def _figures(text: str, client: Client) -> list[Finding]:
    out = []
    derived = numbers.worked_out(client.facts)
    for f in numbers.read(text):
        fact = next(((n, x) for n, x in client.facts
                     if numbers.same_kind(f.kind, x.kind) and numbers.rounds_to(x.value, f)
                     and (f.digits >= 2 or x.value == f.value and (f.kind != "plain" or f.value >= 100))), None)
        if fact:
            sure = f.digits >= 3
            rounded = "" if fact[1].value == f.value else ", rounded"
            why = f"This is the client's {fact[0]}, {fact[1].text}." if sure else \
                f"This could be the client's {fact[0]}, {fact[1].text}{rounded}."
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
    seen = [(m[0].lower(), m.start(), m.end()) for m in words(fold(text))]
    out = []
    for n, source in enumerate(client.sources, 1):
        s = [m[0].lower() for m in words(fold(source))]
        runs = {tuple(s[i:i + RUN]) for i in range(len(s) - RUN + 1)}
        i = 0
        while i + RUN <= len(seen):
            j = i
            while j + RUN <= len(seen) and tuple(w[0] for w in seen[j:j + RUN]) in runs:
                j += 1
            if j > i:
                last = j + RUN - 2
                start, end = seen[i][1], seen[last][2]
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


def _taken(findings: list[Finding], length: int) -> bytearray:
    """One byte for each character of the text, set where a finding stands."""
    out = bytearray(length)
    for f in findings:
        out[f.start:f.end] = b"\x01" * len(f.text)
    return out


def _apart(findings: list[Finding], length: int) -> list[Finding]:
    """Of findings that overlap, keep the longest."""
    out, taken = [], bytearray(length)
    for f in sorted(findings, key=lambda f: -len(f.text)):
        if not any(taken[f.start:f.end]):
            out.append(f)
            taken[f.start:f.end] = b"\x01" * len(f.text)
    return out


def scan(text: str, client: Client, market: list[Company], hints: list[tuple[str, str]] = (),
         enough: int = ENOUGH) -> Scan:
    # An input is safe whatever its name; blank it out but keep every position.
    seen = INPUT.sub(lambda m: "\x00" * len(m[0]), text)
    copies = _copies(seen, client)
    names = _apart(_names(seen, client), len(text))
    figures = _figures(seen, client)

    def apart_from(others, items):
        taken = _taken(others, len(text))
        return [f for f in items if not any(taken[f.start:f.start + len(f.text)])]

    figures = apart_from(names, figures)
    sure = [f for f in figures if f.sure]
    marks = apart_from([*names, *sure, *copies], clues(seen))
    if all(c.what == "size" for c in marks):
        marks = []  # "pick 10 sites" is a step of the work, not a description
    # A rounded size is judged by how many companies it fits, not on its own.
    sizes = [Finding("", c.text, c.start, "") for c in marks if c.what == "size"]
    figures = sure + apart_from(sizes, [f for f in figures if not f.sure])

    described = {c.what: c.value for c in reversed(marks)}
    found = [*names, *apart_from(copies, figures), *copies, *_inputs(text)]
    n, change, after, who = None, set(), 0, []
    if described and market:
        who = fits(described, market)
        n = len(who)
        if n < enough:
            change, after = smallest_change(described, market, enough)
            label = "No company fits" if not n else "1 company fits" if n == 1 else f"{n} companies fit"
            found += [Finding("profile", c.text, c.start, f"{label} all these words together.") for c in marks]
    # A doubtful figure or an input inside the phrase does not settle the hint.
    asked = [Finding("hint", phrase, text.find(phrase), why, False)
             for phrase, why in hints if phrase and phrase in text]
    found += apart_from([f for f in found if f.sure and f.kind not in ("undeclared", "unused")], asked)
    return Scan(sorted(found, key=lambda f: f.start), n, described, [c.name for c in who[:8]], change, after)
