"""Per-entity-type precision/recall/F1 for the regex+checksum detector.

Offline and deterministic: ``python bench/bench.py``. A prediction counts only
on an exact (type, start, end) match with a gold span. ``--live`` additionally
scores the LLM NER path (PERSON/ORG/LOCATION are not in this dataset, so it
reports the merged detector against the same gold spans); it needs a reachable
provider and its numbers are never written to the README.
"""

import argparse
import json
from pathlib import Path

from pii_redactor.detect import TYPE_NAMES, detect

DATASET = Path(__file__).with_name("dataset.jsonl")
START, END = "<!-- bench:start -->", "<!-- bench:end -->"


def load(path: Path = DATASET) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _predict(text: str, live: bool) -> set[tuple[str, int, int]]:
    spans = detect(text)
    if live:
        from pii_redactor.llm_ner import llm_entities, merge

        spans = merge(spans, llm_entities(text)[0])
    return {(s.type, s.start, s.end) for s in spans}


def evaluate(records: list[dict], live: bool = False) -> dict[str, dict[str, float]]:
    tp = dict.fromkeys(TYPE_NAMES, 0)
    fp = dict.fromkeys(TYPE_NAMES, 0)
    fn = dict.fromkeys(TYPE_NAMES, 0)
    for rec in records:
        gold = {(e["type"], e["start"], e["end"]) for e in rec["entities"]}
        pred = _predict(rec["text"], live)
        for t, *_ in gold & pred:
            tp[t] += 1
        for t, *_ in pred - gold:
            if t in fp:
                fp[t] += 1
        for t, *_ in gold - pred:
            fn[t] += 1
    rows = {}
    for t in TYPE_NAMES:
        rows[t] = _prf(tp[t], fp[t], fn[t])
    rows["MICRO"] = _prf(sum(tp.values()), sum(fp.values()), sum(fn.values()))
    return rows


def _prf(tp: int, fp: int, fn: int) -> dict[str, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": p, "recall": r, "f1": f1}


def render(rows: dict[str, dict[str, float]]) -> str:
    lines = ["| Entity type | TP | FP | FN | Precision | Recall | F1 |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for t, m in rows.items():
        name = "**micro-avg**" if t == "MICRO" else t
        lines.append(f"| {name} | {m['tp']} | {m['fp']} | {m['fn']} | "
                     f"{m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} |")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    args = ap.parse_args()
    records = load()
    print(f"{len(records)} records, "
          f"{sum(len(r['entities']) for r in records)} gold entities"
          + (" (live LLM NER merged)" if args.live else " (regex+checksum, offline)"))
    print(render(evaluate(records, args.live)))


if __name__ == "__main__":
    main()
