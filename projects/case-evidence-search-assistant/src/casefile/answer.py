"""Answer = retrieve, then code decides. Every claim is verified against the page text it cites;
no verified evidence means abstain."""

import re
from collections.abc import Callable
from dataclasses import dataclass

from casefile import gateway
from casefile.corpus import DOC_BY_ID
from casefile.index import CaseIndex, Chunk
from casefile.text import content_stems, norm

MIN_COVERAGE = 0.6
MAX_CLAIMS = 3
_WHEN = re.compile(r"^\s*(what time|when|at what time)\b", re.IGNORECASE)
_CLOCK = re.compile(r"\b\d{1,2}:\d{2}\b|\b\d{2}/\d{2}/\d{4}\b")

Chat = Callable[[str, str, str], dict | None]


@dataclass
class Claim:
    text: str
    chunk: Chunk
    start: int
    end: int
    coverage: float
    written_by: str

    def to_dict(self, idx: CaseIndex) -> dict:
        d = DOC_BY_ID[self.chunk.doc]
        return {
            "text": self.text, "doc": d.id, "doc_title": d.title, "doc_type": d.type,
            "page": self.chunk.page, "start": self.start, "end": self.end,
            "quote": idx.page_text(d.id, self.chunk.page)[self.start:self.end],
            "coverage": round(self.coverage, 2), "written_by": self.written_by,
            "superseded_by": idx.superseded_by(self.chunk), "ocr": bool(d.ocr),
        }


def claim_is_valid(idx: CaseIndex, c: dict) -> bool:
    try:
        page = idx.page_text(c["doc"], c["page"])
    except KeyError:
        return False
    return 0 <= c["start"] < c["end"] <= len(page) and page[c["start"]:c["end"]] == c["quote"]


def coverage(q_stems: set[str], chunk: Chunk) -> float:
    if not q_stems:
        return 0.0
    return len(q_stems & set(content_stems(chunk.text))) / len(q_stems)


def _deterministic(idx: CaseIndex, question: str) -> list[Claim]:
    q = set(content_stems(question))
    when = bool(_WHEN.match(question))
    cands = []
    for i, _score in idx.hybrid(question):
        ch = idx.chunks[i]
        cov = coverage(q, ch)
        if cov < MIN_COVERAGE or len(q & set(content_stems(ch.text))) < min(2, len(q)):
            continue
        if when and not _CLOCK.search(ch.text):
            continue
        cands.append((cov, i))
    if not cands:
        return []
    best = max(c for c, _ in cands)
    kept = [i for c, i in cands if c >= 0.75 * best]
    ranked = [i for i, _ in idx.hybrid(question) if i in kept][:MAX_CLAIMS]
    out = [Claim(idx.chunks[i].text, idx.chunks[i], idx.chunks[i].start, idx.chunks[i].end,
                 coverage(q, idx.chunks[i]), "extractive") for i in ranked]
    out.sort(key=lambda c: idx.superseded_by(c.chunk) is not None)
    return out


def _model(idx: CaseIndex, question: str, chat: Chat, visitor: str):
    top = [idx.chunks[i] for i, _ in idx.hybrid(question)[:6]]
    prompt = "Passages:\n" + "\n".join(f"[{n}] {c.text}" for n, c in enumerate(top, 1)) \
        + f"\n\nQuestion: {question}"
    reply = chat(gateway.SYSTEM, prompt, visitor)
    if reply is None:
        return None, {"name": "gateway", "tier": "unreachable",
                      "label": "Gateway unreachable; built-in extractive answerer used."}
    prov = {"name": "gateway", "tier": reply["tier"], "label": reply["label"]}
    if reply["tier"] == "rate-limited":
        prov["label"] += " Built-in extractive answerer used."
        return None, prov
    parsed = gateway.parse_claims(reply["text"])
    if parsed is None:
        prov["label"] = (reply["label"] + " " if reply["label"] else "") + \
            "Reply was not usable JSON; built-in extractive answerer used."
        return None, prov
    out: list[Claim] = []
    for c in parsed[:MAX_CLAIMS]:
        try:
            ch = top[int(c["passage"]) - 1]
            quote = str(c["quote"]).strip()
        except (KeyError, ValueError, IndexError, TypeError):
            continue
        pos = ch.text.find(quote)
        if pos < 0:
            pos = norm(ch.text).find(norm(quote))
            if pos < 0 or not quote:
                continue
            quote = ch.text
            pos = 0
        s = ch.start + pos
        out.append(Claim(str(c.get("answer") or quote)[:300], ch, s, s + len(quote), 1.0,
                         f"model:{reply['tier']}"))
    return out, prov


def answer(idx: CaseIndex, question: str, provider: str = "offline", visitor: str = "",
           chat: Chat = gateway.chat) -> dict:
    question = question.strip()
    prov = {"name": "offline", "tier": "offline", "label": "Built-in extractive answerer, no model."}
    claims: list[Claim] | None = None
    if provider == "gateway":
        claims, prov = _model(idx, question, chat, visitor)
    if claims is None:
        claims = _deterministic(idx, question)
        if provider == "gateway" and prov.get("tier") not in ("unreachable", "offline", "rate-limited"):
            prov = {**prov, "name": "gateway+fallback"}
    verified = [c.to_dict(idx) for c in claims]
    verified = [c for c in verified if claim_is_valid(idx, c)]
    return {
        "question": question,
        "status": "answered" if verified else "abstained",
        "claims": verified,
        "provider": prov,
        "message": "" if verified else
        "Not found in the case file. Routed to the review queue; nothing was guessed.",
    }
