"""Score the three pipelines on documents whose seeds the model never saw."""

from .corpus import make_document
from .engine import PIPELINES, ask, index
from .roles import ROLES, labelled, model_roles, rule_role

EVAL_SEEDS = range(9000, 9040)


def correct(expected: float | None, got: float | None) -> bool:
    if expected is None or got is None:
        return expected is None and got is None
    return abs(expected - got) < 0.5


def run_set(net, seeds, unseen: bool) -> dict:
    kinds: dict[str, dict] = {}
    lines_by_role = {r: {"n": 0, "rules": 0, "model": 0} for r in ROLES}
    failures: list[dict] = []
    grounded = {p: [0, 0] for p in ("rules", "model")}
    for seed in seeds:
        doc = make_document(seed, unseen)
        idx = index(doc.pdf, net)
        for q in doc.questions:
            row = kinds.setdefault(q.kind, {"n": 0, **{p: 0 for p in PIPELINES}})
            row["n"] += 1
            for p in PIPELINES:
                a = ask(idx, q.text, p)
                ok = correct(q.answer, a.value)
                row[p] += ok
                if p != "flat" and a.value is not None:
                    grounded[p][1] += 1
                    grounded[p][0] += ok and any(c.page == q.page for c in a.citations)
                if p == "model" and not ok and len(failures) < 40:
                    failures.append({"document": doc.doc_id, "kind": q.kind, "question": q.text, "expected": q.answer,
                                     "got": a.value, "why": a.reason})
        lines, truth = labelled(seed, unseen)
        for t, r, m in zip(truth, [rule_role(x) for x in lines], model_roles(net, lines)):
            lines_by_role[t]["n"] += 1
            lines_by_role[t]["rules"] += t == r
            lines_by_role[t]["model"] += t == m
    seen, shown = set(), []
    for f in failures:
        if f["kind"] not in seen:
            seen.add(f["kind"])
            shown.append(f)
    return {"documents": len(seeds), "kinds": kinds, "line_roles": lines_by_role, "grounded": grounded, "failures": shown}


def run(net, seeds=EVAL_SEEDS) -> dict:
    return {"same": run_set(net, seeds, False), "unseen": run_set(net, seeds, True)}
