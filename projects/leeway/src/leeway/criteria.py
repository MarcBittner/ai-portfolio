"""Criteria: the yes/no questions a case type turns on, and each case's answers.

Model-written criteria are read from committed files. Keyword criteria are computed here from train rows,
so a new export works with no model at all."""
import hashlib
import json
import re
from collections import Counter
from itertools import pairwise
from pathlib import Path

from . import cut

WORD = re.compile(r"[a-z][a-z-]*")
NEGATIONS = {"no", "not", "without", "never"}
STOP = set("""the and for has have had was were with that this from patient enrollee requested request requests authorization coverage
reimbursement prospective services service her his their she they been are not but who which per all any also other treatment
history diagnosed including after prior previously due there into over than more one two being did does can may its of""".split())


def normal(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'").replace("“", '"').replace("”", '"')).strip().lower()


def verify(found: list[dict], cases: list[dict]) -> tuple[list[dict], list[dict]]:
    """Keep a criterion only if its quote is really in the rationale it names."""
    kept, dropped, keys = [], [], set()
    for c in found:
        quote = str(c.get("quote", ""))
        n = c.get("case")
        source = cases[n - 1] if isinstance(n, int) and 0 < n <= len(cases) else None
        ok = (source is not None and 8 <= len(quote) <= 160 and c.get("key") and c.get("question") and c["key"] not in keys
              and normal(quote) in normal(" ".join(cut.sentences(source["rationale"])) + " " + source["rationale"]))
        if ok:
            keys.add(c["key"])
            kept.append({"key": c["key"], "question": c["question"], "quote": quote, "case_id": source["id"]})
        else:
            dropped.append(c)
    return kept, dropped


def facts_hash(facts: str) -> str:
    return hashlib.sha1(facts.encode()).hexdigest()[:8]


def tokens(text: str) -> set[str]:
    """A negation stays joined to the next word that counts: "no photos" is "no_photos", not "photos"."""
    words, negation = [], ""
    for w in WORD.findall(text.lower()):
        if w in NEGATIONS:
            negation = f"{w}_"
        elif len(w) > 2 and w not in STOP:
            words.append(negation + w)
            negation = ""
    return set(words) | {f"{a} {b}" for a, b in pairwise(words)}


def keyword_criteria(train: list[dict], limit: int = 40) -> list[dict]:
    """The words whose presence in the facts most changes the approval rate, from train rows only."""
    n, yes = len(train), sum(c["approve"] for c in train)
    if n == 0 or yes in (0, n):
        return []
    seen, hit = Counter(), Counter()
    for c in train:
        for t in tokens(c["facts"]):
            seen[t] += 1
            hit[t] += c["approve"]
    base = yes / n
    floor = max(10, n // 50)
    scored = []
    for t, k in seen.items():
        if floor <= k <= n - floor:
            p1, p0 = hit[t] / k, (yes - hit[t]) / (n - k)
            chi = (p1 - p0) ** 2 * k * (n - k) / n / (base * (1 - base))
            scored.append((-chi, t))
    return [{"key": f"mentions:{t}", "question": f"Do the facts mention \"{t}\"?", "term": t} for _, t in sorted(scored)[:limit]]


def answer_keywords(case: dict, crit: list[dict]) -> str:
    have = tokens(case["facts"])
    return "".join("y" if c["term"] in have else "n" for c in crit)


def load_model(directory: Path) -> tuple[dict, dict]:
    """(criteria by type, answers by case id). Empty when an adapter ships no model criteria."""
    path = directory / "criteria.json"
    if not path.exists():
        return {}, {}
    crit = {t: v["criteria"] for t, v in json.loads(path.read_text()).items()}
    labels = {}
    lp = directory / "labels.jsonl"
    if lp.exists():
        with lp.open() as f:
            for line in f:
                r = json.loads(line)
                labels[r["id"]] = r
    return crit, labels
