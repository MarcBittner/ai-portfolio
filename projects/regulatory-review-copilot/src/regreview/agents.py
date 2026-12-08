"""Review agents as a small state graph: classify -> retrieve -> resolve_version -> extract -> verify -> decide.

Code owns every decision that matters: which evidence, which version wins, whether a citation
is real and whether to abstain. The model (optional) only proposes an answer and a quote.
"""

import json
import re
import time
from dataclasses import dataclass, field

from regreview import gateway
from regreview.corpus import DOC_BY_ID
from regreview.ingest import Unit
from regreview.search import Index, SearchConfig, terms

CUES = {"temperature": {"temperature"}, "date": {"date"}}
NUM = r"\d+(?:\.\d+)?"
INTENTS = {
    "duration": re.compile(rf"{NUM} ?(?:months?|weeks?|days?)", re.I),
    "dose": re.compile(rf"{NUM} ?mg(?!/)", re.I),
    "temperature": re.compile(rf"{NUM}-{NUM} ?C\b"),
    "threshold": re.compile(rf"{NUM} ?(?:U/L|mg/dL)"),
    "date": re.compile(r"\d{4}-\d{2}-\d{2}"),
    "count": re.compile(rf"\b{NUM}\b(?! ?(?:percent|months?|weeks?|days?|mg))"),
}


def classify(question: str) -> str:
    q = question.lower()
    if re.search(r"which week|how many (participants|subjects|patients)", q):
        return "count"
    if re.search(r"shelf life|how long|duration|\bweeks?\b|\bmonths?\b|\bdays?\b", q):
        return "duration"
    if re.search(r"upper limit|threshold", q):
        return "threshold"
    if re.search(r"temperature|\bstored?\b", q):
        return "temperature"
    if re.search(r"\bdose\b(?!\s+interruption)|\bmg\b", q):
        return "dose"
    if re.search(r"cutoff|\bdate\b", q):
        return "date"
    if re.search(r"how many|sample size|number of", q):
        return "count"
    return "text"


def extract_value(unit: Unit, intent: str) -> tuple[str, int, int] | None:
    if intent == "text":
        return unit.text, 0, len(unit.text)
    body_start = unit.text.index(" | ") + 3 if unit.kind == "row" else 0
    matches = list(INTENTS[intent].finditer(unit.text, body_start))
    if not matches:
        return None
    m = matches[-1] if "from" in unit.text and " to " in unit.text else matches[0]
    return m.group(0), m.start(), m.end()


@dataclass
class Config:
    search: SearchConfig = field(default_factory=SearchConfig)
    min_coverage: float = 0.75
    resolve_versions: bool = True


@dataclass
class State:
    question: str
    engine: str = "offline"
    visitor: str = ""
    intent: str = "text"
    hits: list = field(default_factory=list)
    best: Unit | None = None
    coverage: float = 0.0
    superseded: list = field(default_factory=list)
    answer: str | None = None
    span: tuple[int, int] | None = None
    status: str = "pending"
    reason: str = ""
    label: str = "offline deterministic extractor"
    engine_used: str = "offline"
    trace: list = field(default_factory=list)


class Pipeline:
    def __init__(self, index: Index, cfg: Config | None = None):
        self.index = index
        self.cfg = cfg or Config()
        self.nodes = {
            "classify": self._classify,
            "retrieve": self._retrieve,
            "resolve_version": self._resolve_version,
            "extract": self._extract,
            "verify": self._verify,
            "decide": self._decide,
        }
        self.edges = {
            "classify": "retrieve",
            "retrieve": "resolve_version",
            "resolve_version": "extract",
            "extract": "verify",
            "verify": "decide",
        }

    def run(self, question: str, engine: str = "offline", visitor: str = "") -> State:
        st = State(question=question, engine=engine, visitor=visitor)
        node: str | None = "classify"
        while node:
            t0 = time.perf_counter()
            note = self.nodes[node](st)
            st.trace.append({"node": node, "note": note, "ms": round((time.perf_counter() - t0) * 1000, 1)})
            node = None if st.status in ("answered", "abstained") else self.edges.get(node)
        return st

    def _classify(self, st: State) -> str:
        st.intent = classify(st.question)
        return f"intent={st.intent}"

    def _retrieve(self, st: State) -> str:
        st.hits = self.index.search(st.question, self.cfg.search)
        qt = self._qterms(st)
        if not st.hits:
            return self._abstain(st, "no evidence retrieved")
        st.best = st.hits[0][0]
        for unit, _ in st.hits:
            if self._fits(unit, st.intent):
                st.best = unit
                break
        st.coverage = round(self.index.coverage(qt, st.best.id), 3)
        d = DOC_BY_ID[st.best.doc_id]
        return (
            f"{len(st.hits)} candidates ({self.cfg.search.retrieval}"
            f"{'+rerank' if self.cfg.search.rerank else ''}); best {d.id} p{st.best.page}, "
            f"coverage {st.coverage}"
        )

    @staticmethod
    def _qterms(st: State) -> list[str]:
        return [t for t in terms(st.question) if t not in CUES.get(st.intent, ())]

    @staticmethod
    def _fits(unit: Unit, intent: str) -> bool:
        return intent == "text" or extract_value(unit, intent) is not None

    def _resolve_version(self, st: State) -> str:
        if not self.cfg.resolve_versions or st.intent == "text":
            return "skipped"
        fam = DOC_BY_ID[st.best.doc_id].family
        qt = self._qterms(st)
        rivals = [
            u
            for u, _ in st.hits
            if DOC_BY_ID[u.doc_id].family == fam
            and self._fits(u, st.intent)
            and self.index.coverage(qt, u.id) >= self.cfg.min_coverage
        ]
        if len(rivals) < 2:
            return "single version"
        rivals.sort(key=lambda u: -DOC_BY_ID[u.doc_id].version)
        latest = rivals[0]
        st.superseded = [
            u for u in rivals[1:] if DOC_BY_ID[u.doc_id].version < DOC_BY_ID[latest.doc_id].version
        ]
        if latest.id != st.best.id:
            st.best = latest
            st.coverage = round(self.index.coverage(qt, latest.id), 3)
        return f"latest version wins: {latest.doc_id}; superseded {[u.doc_id for u in st.superseded]}"

    def _extract(self, st: State) -> str:
        if st.coverage < self.cfg.min_coverage:
            return self._abstain(
                st,
                f"best evidence covers {st.coverage:.1%} of the question terms "
                f"(needs {self.cfg.min_coverage:.1%})",
            )
        if st.engine == "llm":
            note = self._extract_llm(st)
            if st.status == "abstained" or st.answer:
                return note
        found = extract_value(st.best, st.intent)
        if not found:
            return self._abstain(st, f"evidence has no {st.intent} value")
        st.answer, s, e = found
        st.span = (st.best.start + s, st.best.start + e)
        return f"offline extractor -> {st.answer!r}" + (f" [{note}]" if st.engine == "llm" else "")

    def _extract_llm(self, st: State) -> str:
        units = [u for u, _ in st.hits[:5]]
        if st.best in units:
            units.remove(st.best)
        units.insert(0, st.best)
        ctx = "\n".join(f"[{i}] ({u.doc_id} p{u.page}) {u.text}" for i, u in enumerate(units))
        system = (
            "You answer regulatory-review questions only from the numbered evidence. "
            'Reply with JSON only: {"unit": <number>, "answer": "<short answer>", '
            '"quote": "<exact words copied from that unit>"}, or {"answer": null} if the '
            "evidence does not contain the answer."
        )
        try:
            raw, tier, label = gateway.chat(
                system, f"Evidence:\n{ctx}\n\nQuestion: {st.question}", st.visitor
            )
        except gateway.GatewayError as e:
            st.label = f"offline deterministic extractor (LLM gateway unavailable: {e})"
            return f"gateway unavailable: {e}"
        tier_note = f"gateway tier={tier}"
        if tier != "free":
            st.label = f"{label or tier} answered through the gateway (not a frontier model)"
        else:
            st.label = "free hosted model via the shared gateway"
        try:
            obj = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
        except ValueError:
            st.label = "offline deterministic extractor (model reply was not valid JSON)"
            return f"{tier_note}; unparseable reply, using offline extractor"
        if obj.get("answer") is None:
            self._abstain(st, "the model found no supporting evidence")
            st.engine_used = "llm"
            return f"{tier_note}; model abstained"
        try:
            unit = units[int(obj["unit"])]
            quote = str(obj["quote"])
            answer = str(obj["answer"])
        except (KeyError, ValueError, IndexError, TypeError):
            st.label = "offline deterministic extractor (model cited a unit that does not exist)"
            return f"{tier_note}; bad unit reference, using offline extractor"
        i = _find(unit.text, quote)
        if i is None or _find(quote, answer) is None:
            st.label = (
                "offline deterministic extractor (the model's quote was not found in the cited page text)"
            )
            return f"{tier_note}; REJECTED: quote/answer not in {unit.doc_id} p{unit.page}"
        st.best, st.answer, st.engine_used = unit, answer, "llm"
        st.span = (unit.start + i[0], unit.start + i[1])
        return f"{tier_note}; model quote verified in {unit.doc_id} p{unit.page}"

    def _verify(self, st: State) -> str:
        page = self.index.corpus.page_text(st.best.doc_id, st.best.page)
        s, e = st.span
        if e > len(page) or not st.answer or _find(page[s:e], st.answer) is None:
            return self._abstain(st, "citation could not be verified against the page text")
        return f"citation verified: {st.best.doc_id} p{st.best.page} [{s}:{e}]"

    def _decide(self, st: State) -> str:
        st.status = "answered"
        return "answered with verified citation"

    @staticmethod
    def _abstain(st: State, reason: str) -> str:
        st.status, st.reason, st.answer, st.span = "abstained", reason, None, None
        return f"ABSTAIN: {reason}"


def _find(haystack: str, needle: str) -> tuple[int, int] | None:
    norm = lambda s: re.sub(r"\s+", " ", s.strip().lower())  # noqa: E731
    h, n = haystack.lower(), needle.strip().lower()
    i = h.find(n)
    if i >= 0 and n:
        return i, i + len(n)
    return (0, len(haystack)) if n and norm(n) in norm(haystack) else None


def to_result(pipe: Pipeline, st: State) -> dict:
    corpus = pipe.index.corpus
    out = {
        "question": st.question,
        "intent": st.intent,
        "status": st.status,
        "answer": st.answer,
        "coverage": st.coverage,
        "reason": st.reason,
        "trace": st.trace,
        "engine": {"requested": st.engine, "used": st.engine_used, "label": st.label},
        "citation": None,
        "superseded": [],
    }
    if st.status == "answered":
        d = DOC_BY_ID[st.best.doc_id]
        page = corpus.pages[(d.id, st.best.page)]
        out["citation"] = {
            "doc_id": d.id,
            "title": d.title,
            "version": d.version,
            "effective": d.effective,
            "page": st.best.page,
            "start": st.span[0],
            "end": st.span[1],
            "quote": page.text[st.span[0] : st.span[1]],
            "sha": page.sha,
            "verified": True,
        }
        out["superseded"] = [
            {
                "doc_id": u.doc_id,
                "title": DOC_BY_ID[u.doc_id].title,
                "version": DOC_BY_ID[u.doc_id].version,
                "page": u.page,
                "quote": u.text,
            }
            for u in st.superseded
        ]
    return out
