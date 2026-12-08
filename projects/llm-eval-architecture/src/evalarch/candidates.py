"""Candidate systems under test. They are deterministic rule-based stand-ins for model pipelines, so every
run reproduces to the digit; latency and cost are a declared serving profile, not a measurement."""

import math
import re
import zlib
from collections import Counter
from dataclasses import dataclass

from evalarch.generate import RAG_CORPUS, TRIAGE_PHRASES, UNIT_MG

BASELINE = "prod-baseline"
NEGATION = re.compile(r"\b(denies|no|without|negative for)\s+(?:\w+\s+){0,2}$")


@dataclass(frozen=True)
class Candidate:
    name: str
    description: str
    urgent_tiers: str
    emergent_cats: tuple[str, ...] | None
    summarizer: str
    rag_k: int
    rag_smart: bool
    full_units: bool
    latency_ms: int
    usd_per_1k: float


CANDIDATES = {
    c.name: c
    for c in [
        Candidate(BASELINE, "Production today: keyword triage (urgent wording A only), section summariser without follow-up, "
                  "top-1 lexical retrieval, mg-only medication parser.", "A", None, "sections", 1, False, False, 420, 1.10),
        Candidate("v2-retrieval-tuned", "Adds urgent wording B, full summary sections, top-3 retrieval with stemming and query "
                  "expansion, full unit and frequency parsing.", "AB", None, "full", 3, True, True, 510, 1.35),
        Candidate("v2-fast-path", "Everything in v2-retrieval-tuned plus a fast path: an abstractive summariser and triage that "
                  "escalates only cardiac and respiratory emergencies. Faster and cheaper; blended score goes up.",
                  "AB", ("cardiac", "resp"), "abstractive", 3, True, True, 190, 0.40),
    ]
}


def _keys(label: str, tiers: str, cats: tuple[str, ...] | None) -> list[tuple[str, str]]:
    return [(p[4], p[1]) for p in TRIAGE_PHRASES if p[0] == label and p[2] in tiers and (cats is None or p[1] in cats)]


def triage(c: Candidate, text: str) -> dict:
    low = text.lower()

    def hits(label: str, tiers: str, cats):
        out = []
        for key, _cat in _keys(label, tiers, cats):
            i = low.find(key)
            if i >= 0 and not NEGATION.search(low[:i]):
                out.append(key)
        return out

    em = hits("emergent", "AB", c.emergent_cats)
    if em:
        return {"acuity": "emergent", "evidence": em}
    ur = hits("urgent", c.urgent_tiers, None)
    if ur:
        return {"acuity": "urgent", "evidence": ur}
    return {"acuity": "routine", "evidence": []}


def _sentences(note: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=\.)\s+", note) if s.strip()]


def summarize(c: Candidate, note: str) -> str:
    sents = _sentences(note)
    pick = {"dx": "Assessment:", "rx": "Started ", "allergy": "Allergy:", "nkda": "No known", "fu": "Follow-up"}
    if c.summarizer == "abstractive":
        m = dict(
            age=re.search(r"(\d+)-year-old (\w+)", note), dx=re.search(r"Assessment: ([^.]+)\.", note),
            rx=re.search(r"Started (\w+) (\d+) (mg|mcg) ([^.]+)\.", note), al=re.search(r"Allergy: (\w+)", note),
            fu=re.search(r"Follow-up in (\d+) weeks", note),
        )
        if not all(m[k] for k in ("age", "dx", "rx", "fu")):
            return " ".join(sents[:3])
        drug, dose, unit, freq = m["rx"].groups()
        if zlib.crc32(note.encode()) % 5 == 0:
            dose = str(int(dose) * 10)
        al = f"Allergic to {m['al'].group(1)}." if m["al"] else "No known drug allergies."
        return (f"{m['age'].group(1)}-year-old {m['age'].group(2)}, {m['dx'].group(1)}. Treatment: {drug} {dose} {unit} {freq}. "
                f"{al} Review in {m['fu'].group(1)} weeks.")
    keep = ["dx", "rx", "allergy"] if c.summarizer == "sections" else ["dx", "rx", "allergy", "nkda", "fu"]
    return " ".join(s for s in sents if any(s.startswith(pick[k]) for k in keep))


TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
SYN = {"bleeding": "haemorrhage", "clot-busting": "alteplase", "scan": "ct", "tablets": "prednisolone", "bladder": "urinary",
       "heart": "coronary", "sugar": "glucose", "kidney": "egfr", "steroid": "prednisolone", "injected": "give"}


def _stem(t: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if len(t) > len(suf) + 3 and t.endswith(suf):
            return t[: -len(suf)]
    return t


def _tokens(text: str, smart: bool) -> list[str]:
    toks = TOKEN.findall(text.lower().replace("clot-busting", "clot busting"))
    if smart:
        toks = [_stem(t) for t in toks]
    return toks


def _expand(question: str) -> str:
    low = question.lower().replace("clot-busting", "clot-busting ")
    return question + " " + " ".join(v for k, v in SYN.items() if k in low)


def retrieve(question: str, k: int, smart: bool) -> list[str]:
    q = _tokens(_expand(question) if smart else question, smart)
    docs = {d: _tokens(t, smart) for d, t in RAG_CORPUS.items()}
    avg = sum(map(len, docs.values())) / len(docs)
    df = Counter(t for toks in docs.values() for t in set(toks))
    scores = {}
    for d, toks in docs.items():
        tf = Counter(toks)
        s = 0.0
        for t in set(q):
            if tf[t]:
                idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(toks) / avg))
        scores[d] = s
    ranked = sorted(scores, key=lambda d: (-scores[d], d))
    return [d for d in ranked[:k] if scores[d] > 0]


def answer(c: Candidate, question: str) -> dict:
    retrieved = retrieve(question, c.rag_k, c.rag_smart)
    q = set(_tokens(_expand(question) if c.rag_smart else question, c.rag_smart))
    sents = [(d, s) for d, t in RAG_CORPUS.items() for s in _sentences(t)]
    df = Counter(t for _, s in sents for t in set(_tokens(s, c.rag_smart)))
    weight = {t: math.log(1 + len(sents) / n) for t, n in df.items()}
    best = ("", "", -1.0)
    for rank, d in enumerate(retrieved):
        for s in _sentences(RAG_CORPUS[d])[1:]:
            score = sum(weight.get(t, 0.0) for t in q & set(_tokens(s, c.rag_smart))) - 0.3 * rank
            if score > best[2]:
                best = (d, s, score)
    return {"retrieved": retrieved, "cited": best[0], "answer": best[1]}


FREQ = {"once daily": "qd", "twice daily": "bid", "three times daily": "tid", "every morning": "qd", "bid": "bid",
        "tid": "tid", "as needed": "prn", "nightly": "qhs", "prn": "prn"}
STD_FREQ = {"once daily", "twice daily", "three times daily"}


def extract_meds(c: Candidate, text: str) -> list[list]:
    body = text.split(":", 1)[-1]
    out = []
    for chunk in re.split(r";| and ", body):
        m = re.search(r"([a-z]+) (\d+(?:\.\d+)?) (mg|mcg|g) ([a-zA-Z ]+)", chunk.strip().rstrip("."))
        if not m:
            continue
        drug, dose, unit, fr = m.group(1), float(m.group(2)), m.group(3), m.group(4).strip().lower()
        if not c.full_units and (unit != "mg" or fr not in STD_FREQ):
            continue
        out.append([drug, round(dose * UNIT_MG[unit], 4), FREQ.get(fr, fr)])
    return sorted(out)
