"""Skills are markdown files with front matter: the agent reads its thresholds from
them and retrieves the matching section (BM25) for the recommendation."""

from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

SKILLS_DIR = Path(__file__).parent / "skills"


def _val(v: str):
    v = v.strip()
    try:
        return float(v)
    except ValueError:
        return v or None


def _parse(text: str) -> tuple[dict, str]:
    _, front, body = text.split("---", 2)
    meta = {k.strip(): _val(v) for k, _, v in
            (ln.partition(":") for ln in front.strip().splitlines())}
    return meta, body.strip()


@lru_cache(maxsize=1)
def load() -> dict[str, dict]:
    out = {}
    for p in sorted(SKILLS_DIR.glob("*.md")):
        meta, body = _parse(p.read_text())
        sections = [{"heading": h.strip(), "text": t.strip()}
                    for h, t in re.findall(r"^## (.+)\n((?:(?!^## ).*\n?)*)", body, re.M)]
        out[meta["id"]] = {**meta, "sections": sections}
    return out


def threshold(skill_id: str, key: str, default: float) -> float:
    v = load()[skill_id].get(key)
    return float(v) if isinstance(v, float) else default


def _tok(s: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", s.lower())


def search(query: str, k: int = 3) -> list[dict]:
    docs = [(sid, sec, _tok(f"{sid} {sk['title']} {sec['heading']} {sec['text']}"))
            for sid, sk in load().items() for sec in sk["sections"]]
    n = len(docs)
    avg = sum(len(d[2]) for d in docs) / n
    df = Counter(t for d in docs for t in set(d[2]))
    q = _tok(query)
    scored = []
    for sid, sec, toks in docs:
        tf = Counter(toks)
        s = 0.0
        for t in q:
            if t in tf:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(toks) / avg))
        scored.append({"skill": sid, "heading": sec["heading"], "text": sec["text"],
                       "score": round(s, 3)})
    scored.sort(key=lambda r: -r["score"])
    return [r for r in scored[:k] if r["score"] > 0]
