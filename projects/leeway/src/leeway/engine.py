"""Train and test rows in, the autonomy map out."""
from collections import defaultdict
from statistics import NormalDist

from . import gate, learn
from .criteria import keyword_criteria

ORDER = {"run_alone": 0, "no_ai": 1, "suggest": 2, "do_not": 3, "no_data": 4}


def by_type(cases: list[dict]) -> dict[str, list[dict]]:
    out = defaultdict(list)
    for c in cases:
        out[c["type"]].append(c)
    return out


def find_rules(train: list[dict], cfg: dict, model_crit: dict, model_answers: dict) -> dict:
    """Rules for every case type, from train rows alone."""
    rules = {}
    for ctype, rows in by_type(train).items():
        kw = keyword_criteria([c for c in rows if c["has_facts"]])
        entry = {"keyword": {"criteria": kw, "rule": learn.fit(rows, kw, None, cfg["target"])}}
        if ctype in model_crit:
            entry["model"] = {"criteria": model_crit[ctype], "rule": learn.fit(rows, model_crit[ctype], model_answers, cfg["target"])}
        rules[ctype] = entry
    return rules


def build_map(train: list[dict], test: list[dict], rules: dict, cfg: dict, model_answers: dict) -> dict:
    split = "test_years" in cfg["split"]
    tr, te = by_type(train), by_type(test)
    types = []
    for ctype in sorted(set(tr) | set(te)):
        entry = rules.get(ctype, {"keyword": {"criteria": [], "rule": {"paths": [], "train_n": 0, "train_approved": 0}}})
        kind = "model" if "model" in entry else "keyword"
        compare = None
        results = {}
        for name, spec in entry.items():
            ans = model_answers if name == "model" else None
            results[name] = gate.judge(spec["rule"], te.get(ctype, []), gate.viewer(spec["criteria"], ans), cfg["target"], cfg["strict"],
                                       (spec["rule"]["train_approved"], spec["rule"]["train_n"]), check_drift=split)
        if kind == "model":
            k = results["keyword"]
            compare = {"covered": k["covered"], "precision": k["precision"], "floor": k["floor"], "verdict": k["verdict"]}
        spec, r = entry[kind], results[kind]
        if not tr.get(ctype) and r["verdict"] == "no_data":
            r["why"] = "New category: no earlier case carries this label, so there is nothing to learn from."
        types.append({"type": ctype, "label": cfg.get("labels", {}).get(ctype, ctype), "kind": kind, "criteria": spec["criteria"], "rule": spec["rule"], "keyword_comparison": compare,
                      "rule_text": [[learn.describe(c, spec["criteria"]) for c in p["when"]] for p in spec["rule"]["paths"]],
                      "train_cases": len(tr.get(ctype, [])), **r})
    tested = sum(t["verdict"] != "no_data" for t in types)
    if tested:
        z = NormalDist().inv_cdf(1 - 0.025 / tested)
        for t in types:
            t["floor_many"] = gate.wilson(t["right"], t["covered"], z)
    types.sort(key=lambda t: (ORDER[t["verdict"]], -t["later_cases"]))
    counts = {v: sum(t["verdict"] == v for t in types) for v in ORDER}
    attributes = sorted({k for c in [*train, *test] for k in c["attrs"]})
    return {"attributes": attributes, "target": cfg["target"], "strict": cfg["strict"], "types": types, "counts": counts, "types_tested": tested,
            "later_cases": len(test), "earlier_cases": len(train),
            "later_without_facts": sum(not c["has_facts"] for c in test),
            "alone_cases": sum(t["covered"] for t in types if t["verdict"] == "run_alone"),
            "alone_error_bound": sum(t["covered"] * (1 - t["floor"]) for t in types if t["verdict"] == "run_alone"),
            "alone_errors_seen": sum(len(t["errors"]) for t in types if t["verdict"] == "run_alone"),
            "no_ai_cases": sum(t["covered"] for t in types if t["verdict"] == "no_ai")}
