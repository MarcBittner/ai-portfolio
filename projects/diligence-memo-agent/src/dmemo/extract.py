"""Citation-checked term extraction over retrieved chunks.

Retrieval picks the chunks, a term pattern reads a value from them, and every
claim is accepted only if its quoted span is found verbatim at the stated
offsets of the stated page. Anything else becomes ``not_found`` or ``review``.
"""

from dataclasses import dataclass

from dmemo.index import Index
from dmemo.terms import TERMS, Term

AMEND = "lease_amendment"


@dataclass(frozen=True)
class Config:
    ocr_repair: bool = True
    unreadable_check: bool = True


VARIANTS = {
    "full": Config(),
    "no_ocr_repair": Config(ocr_repair=False),
    "no_unreadable_check": Config(unreadable_check=False),
}


def verify(index: Index, c: dict) -> bool:
    doc = index.docs.get(c["doc"])
    if not doc or not 1 <= c["page"] <= len(doc.pages):
        return False
    text = doc.pages[c["page"] - 1].text
    return text[c["start"]:c["end"]] == c["quote"] and c["raw"] in c["quote"]


def _cand(index: Index, term: Term, chunk, m) -> dict:
    d = index.docs[chunk.doc]
    start, end = chunk.start + m.start(), chunk.start + m.end()
    raw = m.group("v")
    return {
        "doc": d.id, "doc_title": d.title, "date": d.date, "page": chunk.page,
        "start": start, "end": end, "quote": chunk.text[m.start():m.end()],
        "raw": raw, "display": term.fmt.format(v=" ".join(raw.split())),
        "scan": d.pages[chunk.page - 1].info["scan"],
    }


def extract_term(index: Index, term: Term, cfg: Config = Config()) -> dict:
    hits = index.search(term.query, term.dtypes, k=8)
    cands, unreadable, seen = [], [], set()
    for h in sorted(hits, key=lambda h: index.docs[h["chunk"].doc].date):
        ch = h["chunk"]
        m = term.pattern.search(ch.text)
        key = (ch.doc, ch.page, ch.start)
        if key in seen:
            continue
        seen.add(key)
        if m:
            c = _cand(index, term, ch, m)
            if verify(index, c):
                cands.append(c)
        elif term.topic and ch.dtype == AMEND and term.topic.search(ch.text):
            d = index.docs[ch.doc]
            unreadable.append({"doc": d.id, "doc_title": d.title, "date": d.date, "page": ch.page})
    base = {"term": term.key, "label": term.label, "section": term.section,
            "retrieved": [{"doc": h["chunk"].doc, "page": h["chunk"].page, "score": h["score"]} for h in hits[:4]]}
    if not cands:
        if unreadable and cfg.unreadable_check:
            u = unreadable[-1]
            return {**base, "status": "review", "value": None, "hint": {"doc": u["doc"], "page": u["page"]},
                    "reason": f"{u['doc_title']} p.{u['page']} changes this term but the value cannot be read"}
        top = base["retrieved"][0] if base["retrieved"] else None
        return {**base, "status": "not_found", "value": None,
                "hint": {"doc": top["doc"], "page": top["page"]} if top else None,
                "reason": "retrieved passages contain no value for this term" if hits
                else "no passage retrieved"}
    win = cands[-1] if term.chain else cands[0]
    earlier = [c for c in cands if c is not win] if term.chain else []
    if term.chain and cfg.unreadable_check:
        later = [u for u in unreadable if u["date"] > win["date"]]
        if later:
            u = later[-1]
            return {**base, "status": "review", "value": None, "hint": {"doc": u["doc"], "page": u["page"]},
                    "reason": f"{u['doc_title']} p.{u['page']} changes this term but the value cannot be read; "
                              f"last readable value is {win['display']} ({win['doc_title']} p.{win['page']})",
                    "last_readable": {k: win[k] for k in ("doc", "page", "display")}}
    out = {**base, "status": "found", "value": win["display"], "doc": win["doc"],
           "hint": {"doc": win["doc"], "page": win["page"]},
           "doc_title": win["doc_title"], "page": win["page"], "start": win["start"], "end": win["end"],
           "quote": win["quote"], "scan": win["scan"],
           "supersedes": [{"doc": c["doc"], "doc_title": c["doc_title"], "page": c["page"],
                           "value": c["display"]} for c in earlier]}
    if win["scan"]:
        out["note"] = "read from a scanned page; confirm against the image"
    return out


def extract_all(index: Index, cfg: Config = Config()) -> list[dict]:
    return [extract_term(index, t, cfg) for t in TERMS]
