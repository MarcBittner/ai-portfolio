"""Deterministic ingestion checks on a prospect corpus: profile, defects with evidence, risks."""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from dataclasses import replace

from vsbench.corpus import Prospect
from vsbench.embed import DIM

LARGEST_CHUNK = 160
DUP_THRESHOLD = 0.15


def norm(v: str) -> str:
    return re.sub(r"[^a-z0-9]", "", v.lower())


def _norm_text(t: str) -> str:
    return " ".join(t.lower().split())


def profile(p: Prospect) -> dict:
    words = sorted(len(d.text.split()) for d in p.docs)
    counts = Counter(d.meta for d in p.docs)
    texts = Counter(_norm_text(d.text) for d in p.docs)
    dups = sum(c - 1 for c in texts.values() if c > 1)
    return {
        "docs": len(p.docs),
        "queries": len(p.queries),
        "queries_with_filter": sum(1 for q in p.queries if q.filter_value),
        "words_p50": words[len(words) // 2],
        "words_p90": words[int(len(words) * 0.9)],
        "words_max": words[-1],
        "filter_field": p.filter_field,
        "filter_values_seen": dict(sorted(counts.items())),
        "duplicate_docs": dups,
        "duplicate_share": round(dups / max(1, len(p.docs)), 3),
        "precomputed_dim": p.precomputed_dim,
        "query_embedder_dim": DIM,
    }


def diagnose(p: Prospect) -> list[dict]:
    """Blocking defects only. Each finding names its cause, its evidence rows and a fix."""
    out: list[dict] = []
    canon = set(p.filter_values)
    bad = [d for d in p.docs if d.meta not in canon]
    if bad:
        groups: dict[str, set[str]] = defaultdict(set)
        for d in bad:
            groups[next((c for c in canon if norm(c) == norm(d.meta)), d.meta)].add(d.meta)
        spellings = {k: sorted(v) for k, v in sorted(groups.items())}
        out.append({
            "code": "metadata_drift",
            "title": f"Filter field '{p.filter_field}' has inconsistent spellings",
            "cause": (f"{len(bad)} of {len(p.docs)} documents carry a '{p.filter_field}' value that "
                      f"is not one of {sorted(canon)}. A filtered query matches exact strings, so "
                      "those documents are invisible to it."),
            "evidence": {"field": p.filter_field, "spellings": spellings,
                         "rows": [d.id for d in bad[:8]], "row_count": len(bad)},
            "fix": f"Normalise '{p.filter_field}' at ingest (trim, upper-case) and re-upsert "
                   f"{len(bad)} records.",
        })
    if p.precomputed_dim is not None and p.precomputed_dim != DIM:
        out.append({
            "code": "dim_mismatch",
            "title": "Supplied vectors do not match the query embedder",
            "cause": (f"The prospect's precomputed vectors have {p.precomputed_dim} dimensions; the "
                      f"query embedder produces {DIM}. An index holds one dimension, so queries "
                      "would be rejected or silently padded."),
            "evidence": {"supplied_dim": p.precomputed_dim, "query_dim": DIM, "rows": []},
            "fix": f"Re-embed the corpus with the same model as the queries ({DIM} dimensions), or "
                   "embed queries with the prospect's model.",
        })
    texts: dict[str, list[str]] = defaultdict(list)
    for d in p.docs:
        texts[_norm_text(d.text)].append(d.id)
    dups = [ids for ids in texts.values() if len(ids) > 1]
    n_dup = sum(len(ids) - 1 for ids in dups)
    if n_dup / max(1, len(p.docs)) >= DUP_THRESHOLD:
        out.append({
            "code": "duplicate_flood",
            "title": "Many documents are exact copies",
            "cause": (f"{n_dup} of {len(p.docs)} documents repeat another document's text, so top "
                      "results fill with copies and storage is inflated."),
            "evidence": {"rows": [ids[-1] for ids in dups[:8]], "row_count": n_dup},
            "fix": "Deduplicate on normalised text before upsert and keep the oldest id.",
        })
    return out


def apply_fix(p: Prospect, code: str) -> Prospect:
    if code == "metadata_drift":
        canon = {norm(c): c for c in p.filter_values}
        return replace(p, docs=tuple(replace(d, meta=canon.get(norm(d.meta), d.meta))
                                     for d in p.docs), defect="none")
    if code == "dim_mismatch":
        return replace(p, precomputed_dim=None, defect="none")
    if code == "duplicate_flood":
        seen: set[str] = set()
        kept = []
        for d in p.docs:
            t = _norm_text(d.text)
            if t not in seen:
                seen.add(t)
                kept.append(d)
        return replace(p, docs=tuple(kept), defect="none")
    raise ValueError(code)


def risks(p: Prospect, findings: list[dict]) -> list[dict]:
    prof = profile(p)
    out: list[dict] = []
    for f in findings:
        out.append({"level": "blocker", "text": f["title"] + ": " + f["cause"],
                    "source": f"corpus field {f['evidence'].get('field', f['code'])}; "
                              f"rows {', '.join(f['evidence'].get('rows', [])[:4]) or 'all'}"})
    long_docs = [d.id for d in p.docs if len(d.text.split()) > LARGEST_CHUNK]
    if long_docs:
        out.append({
            "level": "medium",
            "text": (f"{len(long_docs)} of {len(p.docs)} documents are longer than the largest "
                     f"chunk tested ({LARGEST_CHUNK} words), so a fact can be split or diluted."),
            "source": f"corpus word counts; rows {', '.join(long_docs[:4])}"})
    counts = Counter(d.meta for d in p.docs)
    if counts:
        small_v, small_n = min(counts.items(), key=lambda kv: kv[1])
        share = small_n / len(p.docs)
        out.append({
            "level": "medium" if share < 0.2 else "low",
            "text": (f"The rarest '{p.filter_field}' value ({small_v!r}) covers {share:.0%} of the "
                     "corpus. Post-filtering fetches top results first and then drops the "
                     "non-matching ones, so it can return fewer than k for this value."),
            "source": f"corpus field {p.filter_field}, {small_n} rows"})
    n = prof["queries"]
    margin = 1.96 * math.sqrt(0.9 * 0.1 / n)
    out.append({
        "level": "medium",
        "text": (f"Only {n} labelled queries: a measured hit rate near 0.9 carries about "
                 f"+/-{margin:.2f}. Ask the prospect for 100+ real queries before quoting a number."),
        "source": f"query set, {n} rows"})
    out.append({
        "level": "high",
        "text": (f"The sample is {len(p.docs)} documents; production is {p.prod_docs:,}. List counts, "
                 "latency and the index ranking can change at that scale, so rerun the same "
                 "benchmark on a 1M-vector sample before committing to a design."),
        "source": "call notes (production size)"})
    return out
