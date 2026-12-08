"""Answer pipeline. Code retrieves, scores and decides; a model may only phrase, and code checks it."""
import re
import time
from dataclasses import dataclass, field
from datetime import date

from sqa.kb import AS_OF, STALE_DAYS, Section
from sqa.retrieve import Index
from sqa.text import content_stems, sentence_spans, stem

T_ANSWER = 0.62
T_REVIEW = 0.45
LIB_SIM = 0.6
_AUX = ("do", "does", "did", "is", "are", "was", "were", "can", "could", "will", "would", "has", "have", "should")
_NEG = re.compile(r"\b(not|never|no|prohibited|disabled|cannot|without|neither)\b", re.I)
_FACT = re.compile(r"\d[\d.,]*|[A-Z][A-Za-z]*-\d+")
_NAMES = re.compile(r"(?<!^)(?<![.?!] )\b(?:[A-Z]{2,}[A-Za-z0-9-]*|[A-Z][a-z]+[A-Z][A-Za-z]*)\b")
_CITE = re.compile(r"\[E(\d+)\]")


@dataclass
class Evidence:
    section_id: str
    doc: str
    heading: str
    start: int
    end: int
    text: str
    section_text: str
    reviewed: str
    stale: bool


@dataclass
class Result:
    question: str
    status: str
    confidence: float
    answer: str
    short: str | None
    reason: str
    evidence: list[Evidence] = field(default_factory=list)
    ranking: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    breakdown: dict = field(default_factory=dict)
    library: dict | None = None
    drafted_by: str = "extractive (offline)"
    model: dict | None = None
    trace: list[dict] = field(default_factory=list)

    def public(self) -> dict:
        return self.__dict__ | {"evidence": [e.__dict__ for e in self.evidence]}


def _evidence_for(sec: Section, start: int, end: int) -> Evidence:
    return Evidence(sec.id, sec.doc, sec.heading, start, end, sec.text[start:end], sec.text,
                    sec.reviewed.isoformat(), sec.stale)


def _best_sentences(index: Index, sec: Section, q: list[str], limit: int = 2) -> list[tuple[int, int]]:
    spans = sentence_spans(sec.text)
    scored = []
    for s, e in spans:
        st = set(content_stems(sec.text[s:e]))
        scored.append((sum(index.idf(t) for t in q if t in st), s, e))
    best = max(scored, key=lambda x: (x[0], -x[1]))
    picked = [best]
    for sc, s, e in scored:
        if (s, e) != (best[1], best[2]) and best[0] and sc >= 0.8 * best[0] and len(picked) < limit:
            picked.append((sc, s, e))
    return sorted((s, e) for _, s, e in picked)


def _short(question: str, text: str) -> str | None:
    first = question.strip().lower().split(" ", 1)[0]
    if first not in _AUX:
        return None
    return "No" if _NEG.search(text) else "Yes"


def _jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 0.0


def lookup_library(library: list[dict], question: str) -> tuple[dict | None, float]:
    q = set(content_stems(question))
    best, sim = None, 0.0
    for entry in library:
        s = _jaccard(q, set(content_stems(entry["question"])))
        if s > sim:
            best, sim = entry, s
    return (best, sim) if sim >= LIB_SIM else (None, sim)


def answer_question(index: Index, question: str, *, method: str = "hybrid", gated: bool = True,
                    library: list[dict] | None = None) -> Result:
    trace: list[dict] = []
    t0 = time.perf_counter()

    def mark(stage: str, detail: str):
        trace.append({"stage": stage, "ms": round((time.perf_counter() - t0) * 1000, 2), "detail": detail})

    hits = index.search(question, method, k=5)
    ranking = [{"id": index.sections[i].id, "score": round(s, 4)} for i, s in hits]
    mark("retrieve", f"{method}: " + ", ".join(r["id"] for r in ranking[:3]))
    top = index.sections[hits[0][0]]
    q = sorted(set(content_stems(question)))
    ev_terms = index.sets[hits[0][0]]
    max_idf = index.idf("")
    weight = {t: index.idf(t) if index.df.get(t) else 0.5 * max_idf for t in q}
    total = sum(weight.values()) or 1.0
    cov = sum(w for t, w in weight.items() if t in ev_terms) / total
    missing = sorted((t for t in q if t not in ev_terms), key=lambda t: (-weight[t], t))
    known = [t for t in q if index.df.get(t)]
    anchor = max(known, key=lambda t: (index.idf(t), t)) if known else None
    anchor_missing = anchor is not None and anchor not in ev_terms
    unknown_name = next((n for n in _NAMES.findall(question)
                         if index.df.get(stem(n.lower()), 0) == 0), None)
    agree = 0.0
    if method == "hybrid":
        lists = [index.top_ids(question, "bm25", 3), index.top_ids(question, "dense", 3)]
        agree = sum(top.id in ids for ids in lists) / 2
    else:
        agree = 1.0
    conf = round(0.8 * cov + 0.2 * agree, 3)
    mark("score", f"coverage {cov:.2f}, agreement {agree:.1f}, confidence {conf}")

    spans = _best_sentences(index, top, q)
    evidence = [_evidence_for(top, s, e) for s, e in spans]
    text = " ".join(ev.text for ev in evidence)
    notes: list[str] = []
    lib, sim = lookup_library(library or [], question)
    lib_info = None
    if lib:
        age = (AS_OF - date.fromisoformat(lib["approved"])).days
        lib_info = {"id": lib["id"], "question": lib["question"], "answer": lib["answer"],
                    "approved": lib["approved"], "age_days": age, "similarity": round(sim, 2),
                    "fresh": age <= STALE_DAYS}
        if not lib_info["fresh"]:
            months = age // 30
            notes.append(f"Library answer {lib['id']} ({lib['approved']}) is {months} months old and was not reused.")
    breakdown = {"coverage": round(cov, 3), "agreement": agree, "missing_terms": missing[:4],
                 "anchor": anchor, "source_age_days": top.age_days, "thresholds": [T_REVIEW, T_ANSWER]}

    status, reason = "answered", "Evidence covers the question."
    if gated:
        if unknown_name:
            status, reason = "abstain", f"No document mentions '{unknown_name}'. Routed to a human expert."
        elif conf < T_REVIEW:
            status, reason = "abstain", "Retrieved text does not cover the question. Routed to a human expert."
        elif top.stale:
            status, reason = "needs_review", f"Source last reviewed {top.reviewed} ({top.age_days // 30} months ago)."
        elif conf < T_ANSWER:
            status, reason = "needs_review", f"Partial match (confidence {conf} < {T_ANSWER})."
        elif anchor_missing:
            status, reason = "needs_review", f"The key term '{anchor}' is not in the cited text."
        if lib_info and lib_info["fresh"]:
            if lib["source"] is None or lib["source"] == top.id:
                status, reason = "answered", f"Matches approved answer {lib['id']} from {lib['approved']}."
            elif status != "abstain":
                status = "needs_review"
                reason = f"Approved answer {lib['id']} cites {lib['source']}, retrieval found {top.id}."
    mark("decide", f"{status}: {reason}")

    reused = bool(gated and lib_info and lib_info["fresh"] and status == "answered")
    if status == "abstain":
        return Result(question, status, conf, "", None, reason, [], ranking, notes, breakdown, lib_info,
                      "no answer", None, trace)
    drafted = "extractive (offline)"
    if reused:
        text, drafted = lib["answer"], "approved library answer"
        if lib["source"] is None:
            evidence = []
    return Result(question, status, conf, text, _short(question, text), reason, evidence, ranking, notes,
                  breakdown, lib_info, drafted, None, trace)


def build_prompt(result: Result) -> tuple[str, str]:
    system = ("You answer security questionnaires using ONLY the numbered evidence. "
              "Reply in at most two sentences and end each sentence with the evidence id it relies on, such as [E1].")
    ev = "\n".join(f"[E{i + 1}] {e.text}" for i, e in enumerate(result.evidence))
    return system, f"Question: {result.question}\nEvidence:\n{ev}"


def verify_draft(draft: str, result: Result) -> tuple[bool, str]:
    """Reject a model draft unless every citation exists and every figure appears in the cited evidence."""
    if draft.strip().upper().startswith("NOT_FOUND"):
        return False, "model replied NOT_FOUND"
    ids = [int(x) for x in _CITE.findall(draft)]
    if not ids:
        return False, "draft cites no evidence"
    if any(i < 1 or i > len(result.evidence) for i in ids):
        return False, f"draft cites E{max(ids)} which was not retrieved"
    cited = " ".join(result.evidence[i - 1].text for i in set(ids)).lower()
    body = re.sub(r"\bE\d+\b", "", _CITE.sub("", draft))
    for fact in _FACT.findall(body):
        if fact.rstrip(".,").lower() not in cited:
            return False, f"draft states '{fact.rstrip('.,')}' which is not in the cited text"
    return True, "ok"


def verify_citations(result: Result, index: Index) -> bool:
    by_id = {s.id: s for s in index.sections}
    for ev in result.evidence:
        sec = by_id.get(ev.section_id)
        if not sec or sec.text[ev.start:ev.end] != ev.text or not ev.text:
            return False
    return True
