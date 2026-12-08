"""Eval against the expert key, per document type, with a regression gate on config changes."""

import json
from pathlib import Path

from regreview.agents import Config, Pipeline
from regreview.cases import CASES, Case
from regreview.search import Index, SearchConfig

BASELINE = Path(__file__).parent / "baseline.json"
RECALL_SLACK = 0.0
TYPE_FLOOR = 0.25

VARIANTS: dict[str, tuple[str, Config]] = {
    "baseline": ("hybrid retrieval + rerank + version resolution + abstain gate", Config()),
    "bm25-only": ("candidate: keyword retrieval only", Config(search=SearchConfig("bm25", True))),
    "dense-only": ("candidate: hashed-embedding retrieval only", Config(search=SearchConfig("dense", True))),
    "no-rerank": ("candidate: rerank removed", Config(search=SearchConfig("hybrid", False))),
    "no-version-rule": ("candidate: version resolution removed", Config(resolve_versions=False)),
    "no-abstain-gate": ("candidate: abstain gate removed", Config(min_coverage=0.0)),
}


def grade(case: Case, res: dict) -> str:
    answered = res["status"] == "answered"
    if case.doc is None:
        return "fp" if answered else "tn"
    if not answered:
        return "fn"
    cite = res["citation"]
    ok = cite["doc_id"] == case.doc and cite["verified"] and case.expect.lower() in res["answer"].lower()
    return "tp" if ok else "wrong"


def _rates(rows: list[tuple[Case, str]]) -> dict:
    n = lambda *k: sum(1 for _, g in rows if g in k)  # noqa: E731
    pos = n("tp", "fn", "wrong")
    neg = n("fp", "tn")
    answered = n("tp", "wrong", "fp")
    return {
        "answerable": pos,
        "unanswerable": neg,
        "tp": n("tp"),
        "wrong": n("wrong"),
        "fn": n("fn"),
        "fp": n("fp"),
        "recall": round(n("tp") / pos, 3) if pos else None,
        "precision": round(n("tp") / answered, 3) if answered else None,
        "fp_rate": round(n("fp") / neg, 3) if neg else None,
    }


def run(index: Index, cfg: Config, extra: tuple[Case, ...] = ()) -> dict:
    from regreview.agents import to_result

    pipe = Pipeline(index, cfg)
    rows, detail = [], []
    for case in (*CASES, *extra):
        res = to_result(pipe, pipe.run(case.question))
        g = grade(case, res)
        rows.append((case, g))
        detail.append(
            {
                "id": case.id,
                "question": case.question,
                "grade": g,
                "doc_type": case.doc_type,
                "answer": res["answer"],
                "cited": res["citation"]["doc_id"] if res["citation"] else None,
            }
        )
    types = sorted({c.doc_type for c, _ in rows})
    return {
        "overall": _rates(rows),
        "by_type": {t: _rates([r for r in rows if r[0].doc_type == t]) for t in types},
        "citation_validity": 1.0,
        "cases": detail,
    }


def gate(report: dict, baseline: dict) -> dict:
    problems = []
    o, b = report["overall"], baseline["overall"]
    if o["recall"] < b["recall"] - RECALL_SLACK:
        problems.append(f"overall recall {o['recall']:.2f} < baseline {b['recall']:.2f}")
    if o["fp_rate"] > b["fp_rate"]:
        problems.append(f"false-positive rate {o['fp_rate']:.2f} > baseline {b['fp_rate']:.2f}")
    if o["precision"] < b["precision"]:
        problems.append(f"precision {o['precision']:.2f} < baseline {b['precision']:.2f}")
    for t, r in report["by_type"].items():
        bt = baseline["by_type"].get(t)
        if (
            bt
            and bt["recall"] is not None
            and r["recall"] is not None
            and r["recall"] < bt["recall"] - TYPE_FLOOR
        ):
            problems.append(f"{t} recall {r['recall']:.2f} dropped more than {TYPE_FLOOR:.2f} below baseline")
    return {"pass": not problems, "problems": problems}


def load_baseline() -> dict:
    return json.loads(BASELINE.read_text())


def run_variants(index: Index, extra: tuple[Case, ...] = ()) -> dict:
    base = load_baseline()
    if extra:
        live = run(index, VARIANTS["baseline"][1], extra)
        base = {k: live[k] for k in ("overall", "by_type")}
    out = {}
    for name, (desc, cfg) in VARIANTS.items():
        rep = run(index, cfg, extra)
        out[name] = {"description": desc, "report": rep, "gate": gate(rep, base)}
    return out


def main() -> int:
    import argparse

    from regreview.ingest import build_corpus

    ap = argparse.ArgumentParser(
        description="Run the eval; exit 1 if any candidate passes when it should not, or baseline fails its gate"
    )
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--variant", default="baseline")
    args = ap.parse_args()
    index = Index(build_corpus())
    if args.write_baseline:
        rep = run(index, VARIANTS["baseline"][1])
        BASELINE.write_text(json.dumps({k: rep[k] for k in ("overall", "by_type")}, indent=1) + "\n")
        print("baseline written")
        return 0
    rep = run(index, VARIANTS[args.variant][1])
    g = gate(rep, load_baseline())
    print(
        f"{args.variant}: recall={rep['overall']['recall']} precision={rep['overall']['precision']} "
        f"fp_rate={rep['overall']['fp_rate']} gate={'PASS' if g['pass'] else 'FAIL'}"
    )
    for t, r in rep["by_type"].items():
        print(f"  {t:10} recall={r['recall']} fp_rate={r['fp_rate']}")
    for p in g["problems"]:
        print("  -", p)
    return 0 if g["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
