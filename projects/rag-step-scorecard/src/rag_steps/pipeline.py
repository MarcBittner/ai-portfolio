"""The five-step agent. Retrieval, ranking and checks are real code; model latency is simulated."""

import math
import re
import zlib
from collections import Counter
from dataclasses import asdict, dataclass

from .data import DOCS, MORE_SYNONYMS, QUESTIONS, SYNONYMS

STEPS = ("plan", "retrieve", "rerank", "generate", "verify")
_STOPWORDS = (
    "a an and are at be by can do does for from get how i in is it its long much my need no not of on "
    "or should the their there to up we what when which who with"
)
STOP = frozenset(_STOPWORDS.split())
# Illustrative list prices, USD per million tokens (input, output).
PRICES = {"large": (3.0, 15.0), "small": (0.25, 1.25)}


@dataclass(frozen=True)
class Version:
    name: str
    note: str
    rewrite: bool
    top_k: int
    context_docs: int
    title_weight: int
    model: str
    wide_synonyms: bool = False


VERSIONS = {
    v.name: v
    for v in (
        Version("v1-prod", "Shipped today: query rewrite, 3 documents, large model", True, 6, 3, 1, "large"),
        Version("v2-cheap", "Cost cut: no rewrite, 1 document, small model", False, 6, 1, 1, "small"),
        Version(
            "v3-tuned",
            "Fix: wider rewrite list, title-weighted rerank, 2 documents, large model",
            True,
            6,
            2,
            3,
            "large",
            True,
        ),
    )
}


def words(text: str) -> list[str]:
    out = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w in STOP:
            continue
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


_DOC_WORDS = {d[0]: Counter(words(d[1] + " " + d[2])) for d in DOCS}
_BY_ID = {d[0]: d for d in DOCS}
_AVG = sum(sum(c.values()) for c in _DOC_WORDS.values()) / len(_DOC_WORDS)


def idf(term: str) -> float:
    n = sum(1 for c in _DOC_WORDS.values() if term in c)
    return math.log(1 + (len(DOCS) - n + 0.5) / (n + 0.5))


def bm25(query: list[str], doc_id: str) -> float:
    c = _DOC_WORDS[doc_id]
    norm = 1.2 * (0.25 + 0.75 * sum(c.values()) / _AVG)
    return math.fsum(idf(t) * c[t] * 2.2 / (c[t] + norm) for t in sorted(set(query)) if t in c)


def tokens(text: str) -> int:
    return math.ceil(len(text) / 4)


def jitter(*key: str) -> float:
    return 0.8 + (zlib.crc32("|".join(key).encode()) % 1000) / 1000 * 0.5


def rewrite(question: str, wide: bool = False) -> str:
    table = SYNONYMS | MORE_SYNONYMS if wide else SYNONYMS
    extra = [table[w] for w in re.findall(r"[a-z]+", question.lower()) if w in table]
    return " ".join([question, *extra])


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=\.)\s+", text) if s.strip()]


def answer_from(query: list[str], doc_ids: list[str], model: str) -> tuple[str, str]:
    """Offline stand-in for the model: quote the best matching document."""
    best = None
    for rank, doc_id in enumerate(doc_ids):
        for s in sentences(_BY_ID[doc_id][2]):
            score = math.fsum(idf(t) for t in set(query) & set(words(s))) + bm25(query, doc_id) - rank * 0.1
            if best is None or score > best[0]:
                best = (score, s, doc_id)
    _, sentence, doc_id = best
    # The large model quotes the whole passage; the small one stops at a single sentence.
    return (_BY_ID[doc_id][2] if model == "large" else sentence), doc_id


def step(name: str, ms: float, passed: bool, detail: str, cost: float = 0.0, tok: int = 0) -> dict:
    return {
        "step": name,
        "ms": round(ms),
        "cost_usd": cost,
        "tokens": tok,
        "passed": passed,
        "detail": detail,
    }


def cost_of(model: str, tin: int, tout: int) -> float:
    pin, pout = PRICES[model]
    return (tin * pin + tout * pout) / 1_000_000


def run(version: Version, question: tuple) -> dict:
    qid, slice_, text, gold, fact = question
    query_text = rewrite(text, version.wide_synonyms) if version.rewrite else text
    query = words(query_text)
    gold_words = set(words(_BY_ID[gold][1]))
    spans = []

    tin, tout = tokens(text) + 180, tokens(query_text)
    planned = bool(gold_words & set(query))
    spans.append(
        step(
            "plan",
            (320 if version.rewrite else 5) * jitter(version.name, qid, "plan"),
            planned,
            f"search query: {query_text}"
            if planned
            else f"query shares no term with the target topic: {query_text}",
            cost_of("small", tin, tout) if version.rewrite else 0.0,
            tin + tout if version.rewrite else 0,
        )
    )

    scored = sorted(((bm25(query, d[0]), d[0]) for d in DOCS), key=lambda x: (-x[0], x[1]))
    hits = [d for s, d in scored[: version.top_k] if s > 0] or [scored[0][1]]
    spans.append(
        step(
            "retrieve",
            45 * jitter(version.name, qid, "retrieve"),
            gold in hits,
            f"top {len(hits)}: {', '.join(hits)}; needed {gold}",
        )
    )

    def rank_key(d: str):
        title = math.fsum(idf(t) for t in set(query) & set(words(_BY_ID[d][1])))
        return (-(bm25(query, d) + (version.title_weight - 1) * title), d)

    context = sorted(hits, key=rank_key)[: version.context_docs]
    spans.append(
        step(
            "rerank",
            (30 + 12 * len(hits)) * jitter(version.name, qid, "rerank"),
            gold in context,
            f"context: {', '.join(context)}; needed {gold}",
        )
    )

    answer, cited = answer_from(query, context, version.model)
    ctx_tokens = sum(tokens(_BY_ID[d][2]) for d in context) + tokens(text) + 350
    out_tokens = tokens(answer) + 20
    base, per_tok = (700, 14) if version.model == "large" else (220, 5)
    correct = fact.lower() in answer.lower()
    spans.append(
        step(
            "generate",
            (base + per_tok * out_tokens + 0.4 * ctx_tokens) * jitter(version.name, qid, "generate"),
            correct,
            f"answer states “{fact}”" if correct else f"answer is missing “{fact}”",
            cost_of(version.model, ctx_tokens, out_tokens),
            ctx_tokens + out_tokens,
        )
    )

    grounded = cited == gold
    spans.append(
        step(
            "verify",
            12 * jitter(version.name, qid, "verify"),
            grounded,
            f"cites {cited}" if grounded else f"cites {cited}, the answer lives in {gold}",
        )
    )
    first_fail = next((s["step"] for s in spans if not s["passed"]), None)
    return {
        "version": asdict(version),
        "id": qid,
        "slice": slice_,
        "question": text,
        "answer": answer,
        "cited": cited,
        "context": context,
        "fact": fact,
        "passed": correct and grounded,
        "first_failed_step": first_fail,
        "ms": sum(s["ms"] for s in spans),
        "cost_usd": math.fsum(s["cost_usd"] for s in spans),
        "spans": spans,
    }


def question_by_id(qid: str) -> tuple | None:
    return next((q for q in QUESTIONS if q[0] == qid), None)


def doc(doc_id: str) -> tuple:
    return _BY_ID[doc_id]
