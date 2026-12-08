"""Sentence-level claim checker. Deterministic; the model never grades itself."""
import re
from dataclasses import dataclass, field

from appwriter.facts import BANNED, FACT_BY_ID
from appwriter.textutil import numbers, tokens

CITE = re.compile(r"\[(F\d+)\]")
FILLER = {"role", "bring", "excited", "keen", "would", "love", "glad", "look", "hear", "thank", "learn"}
ALL_CHECKS = ("citation", "numbers", "banned", "forbid", "support", "echo")


@dataclass
class Verdict:
    sentence: str
    cited: list[str]
    flags: list[dict] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.flags


def _longest_shared_run(a: list[str], b: list[str]) -> int:
    best = 0
    index: dict[str, list[int]] = {}
    for i, w in enumerate(b):
        index.setdefault(w, []).append(i)
    for i, w in enumerate(a):
        for j in index.get(w, []):
            k = 0
            while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]:
                k += 1
            best = max(best, k)
    return best


def _raw_words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def check_sentence(sentence: str, posting: str = "", checks: tuple[str, ...] = ALL_CHECKS,
                   support_min: float = 0.6, echo_max: int = 7) -> Verdict:
    cited = CITE.findall(sentence)
    v = Verdict(sentence, cited)
    body = CITE.sub("", sentence).strip()
    low = body.lower()

    def flag(kind: str, why: str) -> None:
        if kind in checks:
            v.flags.append({"check": kind, "why": why})

    known = [FACT_BY_ID[c] for c in cited if c in FACT_BY_ID]
    if not cited:
        flag("citation", "no source fact cited")
    elif len(known) != len(cited):
        flag("citation", "cites a fact id that does not exist")
    for phrase in BANNED:
        if phrase in low:
            flag("banned", f"banned phrase: {phrase}")
    if known:
        allowed = set().union(*(numbers(f.text) for f in known))
        for n in sorted(numbers(body) - allowed):
            flag("numbers", f"number {n} is not in the cited fact")
        for f in known:
            for phrase in f.forbid:
                if phrase in low:
                    flag("forbid", f"{f.id} does not support: {phrase}")
        src = set(tokens(" ".join(f.text + " " + f.tags for f in known)))
        content = [t for t in tokens(body) if t not in FILLER and not t.isdigit()]
        if content:
            share = sum(t in src for t in content) / len(content)
            if share < support_min:
                flag("support", f"only {share:.0%} of the content words appear in the cited fact")
    if posting:
        run = _longest_shared_run(_raw_words(body), _raw_words(posting))
        if run > echo_max:
            flag("echo", f"repeats {run} words in a row from the posting")
    return v


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z])|\n+", text.strip())
    return [p.strip() for p in parts if len(p.strip()) > 3]


def check_text(text: str, posting: str = "", **kw) -> list[Verdict]:
    return [check_sentence(s, posting, **kw) for s in split_sentences(text)]
