"""Agreement, calibration and the context search."""

import random
from collections import Counter

from .judge import candidate_pool, score, train
from .world import AUDIENCES, CONFIGS, EVAL_CONFIGS, ISSUES, RUBRIC, eval_set, rate, write

TARGET = 0.7


def kappa(pred: list[bool], truth: list[bool]) -> float:
    n = len(pred)
    po = sum(p == t for p, t in zip(pred, truth)) / n
    a, b = sum(pred) / n, sum(truth) / n
    pe = a * b + (1 - a) * (1 - b)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def interval(pred, truth, rounds=400) -> tuple[float, float]:
    rng = random.Random(11)
    n = len(pred)
    vals = []
    for _ in range(rounds):
        idx = [rng.randrange(n) for _ in range(n)]
        vals.append(kappa([pred[i] for i in idx], [truth[i] for i in idx]))
    vals.sort()
    return vals[int(0.025 * rounds)], vals[int(0.975 * rounds) - 1]


def ece(probs: list[float], truth: list[bool], bins=8) -> float:
    total = 0.0
    for b in range(bins):
        sel = [(p, t) for p, t in zip(probs, truth) if min(int(p * bins), bins - 1) == b]
        if sel:
            total += abs(sum(p for p, _ in sel) - sum(t for _, t in sel)) / len(probs)
    return total


def held_out(writer: str, mine: tuple) -> list[dict]:
    used = {m[0] for m in mine}
    return [a for a in eval_set(writer) if a["split"] == "test" and a["id"] not in used]


def agreement(writer: str, b_labels: int, mine: tuple) -> dict:
    model = train(b_labels, mine)
    items = held_out(writer, mine)
    probs, raw = score(model, items), score(model, items, calibrated=False)
    lines = []
    for d in RUBRIC:
        truth = [a["label"][d] for a in items]
        pred = [p[d] >= 0.5 for p in probs]
        pairs = [(0, 1), (0, 2), (1, 2)]
        human = sum(kappa([a["raters"][i][d] for a in items], [a["raters"][j][d] for a in items]) for i, j in pairs) / 3
        low, high = interval(pred, truth)
        lines.append(
            {
                "line": d,
                "kappa": kappa(pred, truth),
                "low": low,
                "high": high,
                "human": human,
                "missed": sum(p and not t for p, t in zip(pred, truth)),
                "false_alarm": sum(t and not p for p, t in zip(pred, truth)),
                "ece_raw": ece([p[d] for p in raw], truth),
                "ece": ece([p[d] for p in probs], truth),
            }
        )
    failing = [x["line"] for x in lines if x["kappa"] < TARGET]
    return {
        "writer": writer,
        "items": len(items),
        "trained_on": model[2],
        "target": TARGET,
        "lines": lines,
        "trusted": not failing,
        "failing": failing,
        "pool": len(candidate_pool()),
    }


def answers(writer: str, b_labels: int, mine: tuple) -> list[dict]:
    model = train(b_labels, mine)
    items = held_out(writer, ())
    out = []
    for a, p in zip(items, score(model, items)):
        wrong = [d for d in RUBRIC if (p[d] >= 0.5) != a["label"][d]]
        votes = Counter()
        for r in a["raters"]:
            votes.update(d for d in RUBRIC if r[d])
        out.append(
            {
                "id": a["id"],
                "question": a["question"],
                "text": a["text"],
                "source": {k: a["source"][k] for k in ("id", "audience", "issue", "message", "lift", "n", "wave")},
                "judge": p,
                "raters": {d: votes[d] for d in RUBRIC},
                "label": a["label"],
                "disagrees": wrong,
            }
        )
    out.sort(key=lambda r: (not r["disagrees"], r["id"]))
    return out


def search(writer: str, b_labels: int, mine: tuple) -> dict:
    """Pick the context settings the judge likes best on tuning questions, then check them on held-out ones."""
    model = train(b_labels, mine)
    pairs = {s: sorted({(a["issue"], a["audience"]) for a in eval_set(writer) if a["split"] == s}) for s in ("calibrate", "test")}
    assert all(i in ISSUES and a in AUDIENCES for s in pairs.values() for i, a in s)
    rows = []
    for config in CONFIGS:
        row = {"k": config[0], "current_only": config[1], "audience_filter": config[2], "strict": config[3]}
        for split, name in (("calibrate", "tune"), ("test", "held")):
            batch = [write(writer, i, a, v, config) for i, a in pairs[split] for v in (0, 1)]
            row[f"{name}_judge"] = sum(all(p[d] >= 0.5 for d in RUBRIC) for p in score(model, batch)) / len(batch)
            raters = [rate(x, f"{x['question']}|{x['text']}") for x in batch]
            row[f"{name}_raters"] = sum(all(sum(r[d] for r in rs) >= 2 for d in RUBRIC) for rs in raters) / len(batch)
            row[f"{name}_n"] = len(batch)
        rows.append(row)
    best = max(rows, key=lambda r: (r["tune_judge"], -r["k"]))
    start = next(r for r, c in zip(rows, CONFIGS) if c == EVAL_CONFIGS[1])
    rows.sort(key=lambda r: (-r["tune_judge"], r["k"]))
    return {"best": best, "start": start, "rows": rows}
