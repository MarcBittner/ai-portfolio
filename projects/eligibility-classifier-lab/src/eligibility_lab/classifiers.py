"""Deterministic candidate classifiers. Each is a configuration of the same pipeline so an
experiment is a switch you can read, not a new system.

retrieval-v1       TF-IDF retrieval of the nearest rule; the rule's label is the answer.
retrieval-v2       v1 + rule cues, an exclusion pass (non-goods, claims, bundles, medical-grade
                   textiles) and negation handling.
retrieval-v2-wide  v2 tuned for recall: exclusion pass off, the first rule in rulebook order that has a cue wins.
"""

import math
import re
from collections import Counter
from dataclasses import asdict, dataclass

from .rulebook import ELIGIBLE, INELIGIBLE, LMN, RULE_BY_ID, RULES

_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset({
    "the", "and", "for", "with", "from", "that", "this", "are", "use", "used", "such", "even",
    "when", "their", "only", "one", "any", "all", "has", "have", "its", "not", "can", "per",
})
NEUTRAL = ("sugar-free", "zero sugar", "no sugar added", "no sugar")
BUNDLE = re.compile(r"\b(bundle|gift box)\b")


@dataclass(frozen=True)
class Config:
    name: str
    cues: bool = False
    exclusions: bool = False
    neutralize: bool = False
    first_match: bool = False
    min_cosine: float = 0.0

    def params(self) -> dict:
        d = asdict(self)
        d.pop("name")
        return d


PRESETS: dict[str, Config] = {
    "retrieval-v1": Config("retrieval-v1"),
    "retrieval-v2": Config("retrieval-v2", cues=True, exclusions=True, neutralize=True),
    "retrieval-v2-wide": Config("retrieval-v2-wide", cues=True, neutralize=True, first_match=True),
}
DESCRIPTIONS = {
    "retrieval-v1": "Production today: nearest rule by TF-IDF similarity, nothing else.",
    "retrieval-v2": "Hypothesis: cues + an exclusion pass fix products that borrow eligible "
                    "words (a pillow mist, a treadmill warranty).",
    "retrieval-v2-wide": "Tuned for recall: drops the exclusion pass so fewer eligible products "
                         "are refused. Deliberately regressed.",
}


def _tokens(text: str) -> list[str]:
    return [w.rstrip("s") for w in _WORD.findall(text.lower()) if len(w) > 2 and w not in _STOP]


class _Index:
    def __init__(self) -> None:
        self.rules = [r for r in RULES if r.id != "R11"]
        docs = [Counter(_tokens(f"{r.name} {r.text} {' '.join(r.cues)}")) for r in self.rules]
        n = len(docs)
        df = Counter(t for d in docs for t in d)
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}
        self.vec = [self._norm({t: c * self.idf[t] for t, c in d.items()}) for d in docs]

    @staticmethod
    def _norm(v: dict) -> dict:
        s = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / s for t, x in v.items()}

    def rank(self, title: str, desc: str) -> list[tuple[str, float]]:
        q = Counter(_tokens(title) * 2 + _tokens(desc))
        qv = self._norm({t: c * self.idf[t] for t, c in q.items() if t in self.idf})
        scored = [(r.id, sum(w * v.get(t, 0.0) for t, w in qv.items()))
                  for r, v in zip(self.rules, self.vec, strict=True)]
        return sorted(scored, key=lambda x: (-x[1], x[0]))


_INDEX = _Index()


def retrieve(title: str, desc: str, k: int = 3) -> list[tuple[str, float]]:
    return _INDEX.rank(title, desc)[:k]


def _cue_hits(rule_id: str, text: str) -> int:
    return sum(1 for c in RULE_BY_ID[rule_id].cues if re.search(rf"\b{re.escape(c)}", text))


def _clean(text: str, neutralize: bool) -> str:
    text = text.lower()
    if neutralize:
        for p in NEUTRAL:
            text = text.replace(p, " ")
    return text


@dataclass
class Prediction:
    label: str
    rule: str | None
    confidence: float
    trace: str


def classify(title: str, desc: str, cfg: Config) -> Prediction:
    text = _clean(f"{title}. {desc}", cfg.neutralize)
    ranked = retrieve(title, desc, 3)
    if cfg.exclusions:
        for rid in ("R9", "R10"):
            if _cue_hits(rid, text):
                return Prediction(INELIGIBLE, rid, 0.95, f"exclusion pass: {rid} cue present")
        if BUNDLE.search(text):
            parts = re.split(r",| and ", _clean(desc, cfg.neutralize))
            bad = [p.strip() for p in parts if _cue_hits("R7", p) or _cue_hits("R8", p)]
            if bad:
                return Prediction(INELIGIBLE, "R11", 0.9, f"bundle holds an excluded part: {bad[0]}")
        if _cue_hits("R12", text):
            return Prediction(ELIGIBLE, "R12", 0.9, "medical-grade textile")
    if cfg.cues:
        scores = {r.id: _cue_hits(r.id, text) for r in _INDEX.rules}
        top = max(scores.values())
        if top:
            if cfg.first_match:
                tied = [rid for rid, s in scores.items() if s]
            else:
                tied = sorted((rid for rid, s in scores.items() if s == top),
                              key=lambda i: (RULE_BY_ID[i].label != INELIGIBLE, int(i[1:])))
            rid = tied[0]
            return Prediction(RULE_BY_ID[rid].label, rid, min(0.5 + 0.15 * top, 0.95),
                              f"{scores[rid]} cue(s) for {rid}" + (f", also {tied[1:]}" if len(tied) > 1 else ""))
    rid, cos = ranked[0]
    if cos < cfg.min_cosine:
        return Prediction(LMN, None, cos, "no rule above the similarity floor: route to review")
    return Prediction(RULE_BY_ID[rid].label, rid, round(cos, 3), f"nearest rule {rid} (cosine {cos:.2f})")
