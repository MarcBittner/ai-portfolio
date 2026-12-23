"""Pairwise precision, recall and error rates against the labelled truth, per entity type and segment."""

from __future__ import annotations

from itertools import combinations

from .synth import Record


def _linked(records: list[Record], key) -> set[tuple[str, str]]:
    groups: dict[str, list[str]] = {}
    for r in records:
        groups.setdefault(key(r), []).append(r.id)
    return {p for ids in groups.values() for p in combinations(sorted(ids), 2)}


def errors(records: list[Record], cluster_of: dict[str, str]) -> tuple[set, set, set]:
    truth = _linked(records, lambda r: r.truth)
    found = _linked(records, lambda r: cluster_of[r.id])
    return found & truth, found - truth, truth - found


def measure(records: list[Record], cluster_of: dict[str, str]) -> list[dict]:
    segment_of = {r.id: (r.kind, r.segment) for r in records}
    hit, wrong, missed = errors(records, cluster_of)
    keys = [("company", "all"), ("person", "all")] + sorted({(r.kind, r.segment) for r in records})
    rows = []
    for kind, segment in keys:
        def inside(pair, kind=kind, segment=segment) -> bool:
            return any(segment_of[i][0] == kind and segment in ("all", segment_of[i][1]) for i in pair)

        tp = sum(map(inside, hit))
        fp = sum(map(inside, wrong))
        fn = sum(map(inside, missed))
        ids = [i for i, (k, s) in segment_of.items() if k == kind and segment in ("all", s)]
        outside = {i for i, (k, _) in segment_of.items() if k == kind}
        n, m = len(ids), len(outside) - len(ids)
        negatives = n * (n - 1) // 2 + n * m - tp - fn
        rows.append(
            {
                "kind": kind,
                "segment": segment,
                "true_links": tp,
                "false_links": fp,
                "missed_links": fn,
                "precision": round(tp / (tp + fp), 4) if tp + fp else 1.0,
                "recall": round(tp / (tp + fn), 4) if tp + fn else 1.0,
                "false_positive_rate": round(fp / negatives, 6) if negatives else 0.0,
                "false_negative_rate": round(fn / (tp + fn), 4) if tp + fn else 0.0,
            }
        )
    return rows
