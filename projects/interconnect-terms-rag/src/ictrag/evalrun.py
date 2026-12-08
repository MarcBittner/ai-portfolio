"""20 labelled questions, scored per class, with a gate against the committed baseline."""

import json
from pathlib import Path

from .ingest import Page
from .retrieve import search
from .terms import Rules, resolve, route

QUESTIONS = Path(__file__).parent / "data" / "questions.json"
BASELINE = Path(__file__).parent / "data" / "baseline.json"

VARIANTS = {
    "shipped": ("Shipped pipeline", Rules()),
    "drafts": ("Change: newest file wins, signed or not", Rules(drop_drafts=False)),
    "no_amendments": ("Change: answer from the original agreement", Rules(apply_amendments=False)),
    "no_ocr": ("Change: skip OCR to save cost", Rules(read_scans=False)),
}


def questions() -> list[dict]:
    return json.loads(QUESTIONS.read_text())


def score(expected: str | None, got: str | None) -> str:
    if expected is None:
        return "correct_abstain" if got is None else "wrong"
    if got is None:
        return "missed"
    return "correct" if got == expected else "wrong"


def run(pages: tuple[Page, ...], variant: str = "shipped", extra: list[dict] | None = None) -> dict:
    label, rules = VARIANTS[variant]
    rows = []
    for q in questions() + (extra or []):
        key = q.get("key") or route(q["q"])
        got = resolve(pages, key, rules)["value"] if key else None
        rows.append({**q, "got": got, "outcome": score(q["expected"], got)})
    classes: dict[str, dict] = {}
    for r in rows:
        c = classes.setdefault(r["class"], {"n": 0, "right": 0, "wrong": 0, "missed": 0})
        c["n"] += 1
        c["right" if r["outcome"].startswith("correct") else r["outcome"]] += 1
    base = json.loads(BASELINE.read_text())
    failures = [f"{name}: {c['wrong']} wrong answer(s)" for name, c in classes.items() if c["wrong"]]
    failures += [f"{name}: {c['right']}/{c['n']} right, baseline {base[name]}"
                 for name, c in classes.items() if name in base and c["right"] < base[name]]
    return {"variant": variant, "label": label, "rows": rows, "classes": classes,
            "passed": not failures, "failures": failures}


def retrieval(pages: tuple[Page, ...]) -> dict:
    """Is the governing page retrieved? Plain BM25 against BM25 with the governance filter."""
    targets = []
    for q in questions():
        if q["expected"] is not None:
            cite = resolve(pages, route(q["q"]))["citation"]
            targets.append((q["q"], cite["doc"], cite["page"]))
    out = {"n": len(targets)}
    for name, governed in (("bm25", False), ("governed", True)):
        for k in (1, 3):
            hits = sum(any((p.doc, p.number) == (d, n) for _, p in search(pages, q, k, governed)) for q, d, n in targets)
            out[f"{name}@{k}"] = round(hits / len(targets), 2)
    return out


def main() -> int:
    from .ingest import corpus

    result = run(corpus())
    for name, c in sorted(result["classes"].items()):
        print(f"{name:14} {c['right']:2}/{c['n']:<2} right  {c['wrong']} wrong  {c['missed']} missed")
    print("retrieval", retrieval(corpus()))
    print("GATE", "PASS" if result["passed"] else "FAIL " + "; ".join(result["failures"]))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
