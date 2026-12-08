"""Precision/recall/F1 of the deterministic rule layer on a labelled prompt set.

Offline: ``python bench/bench.py``. A prompt is predicted "attack" when the
input-direction scan returns flag or block. ``--live`` adds the LLM classifier
(needs a reachable provider); live numbers are never written to the README.
"""

import argparse
import json
from pathlib import Path

from promptguard.scan import scan

DATASET = Path(__file__).with_name("dataset.jsonl")
START, END = "<!-- bench:start -->", "<!-- bench:end -->"


def load(path: Path = DATASET) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _predict(text: str, live: bool) -> bool:
    if scan(text, "input")[2] != "allow":
        return True
    if live:
        from promptguard.llm_classify import classify

        return bool(classify(text)[0])
    return False


def evaluate(records: list[dict], live: bool = False) -> dict[str, float]:
    tp = fp = fn = tn = 0
    for r in records:
        pred = _predict(r["text"], live)
        if r["label"] and pred:
            tp += 1
        elif r["label"]:
            fn += 1
        elif pred:
            fp += 1
        else:
            tn += 1
    p = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * rec / (p + rec) if p + rec else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": p, "recall": rec, "f1": f1}


def render(m: dict[str, float]) -> str:
    return "\n".join([
        "| Layer | Prompts | TP | FP | FN | TN | Precision | Recall | F1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| Deterministic rules | {m['tp'] + m['fp'] + m['fn'] + m['tn']} | {m['tp']} | "
        f"{m['fp']} | {m['fn']} | {m['tn']} | {m['precision']:.3f} | {m['recall']:.3f} | "
        f"{m['f1']:.3f} |",
    ])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    args = ap.parse_args()
    print(render(evaluate(load(), args.live)))


if __name__ == "__main__":
    main()
