from model_eval_sandbox.heldout import LABELS


def score(preds: dict, labels: dict, items: list[dict]) -> dict:
    modality = {i["id"]: i["modality"] for i in items}
    n = len(labels)
    correct = abstained = 0
    per_class = {c: {"tp": 0, "fp": 0, "fn": 0} for c in LABELS}
    per_mod: dict[str, list[int]] = {}
    for rid, truth in labels.items():
        guess = preds.get(rid)
        valid = guess in LABELS
        abstained += not valid
        hit = valid and guess == truth
        correct += hit
        per_class[truth]["fn" if not hit else "tp"] += 1
        if valid and not hit:
            per_class[guess]["fp"] += 1
        m = per_mod.setdefault(modality[rid], [0, 0])
        m[0] += hit
        m[1] += 1
    cls = {}
    for c, v in per_class.items():
        p = v["tp"] / (v["tp"] + v["fp"]) if v["tp"] + v["fp"] else 0.0
        r = v["tp"] / (v["tp"] + v["fn"]) if v["tp"] + v["fn"] else 0.0
        cls[c] = {"precision": round(p, 3), "recall": round(r, 3)}
    return {"n": n, "accuracy": round(correct / n, 3), "abstained": abstained, "per_class": cls,
            "per_modality": {m: round(a / b, 3) for m, (a, b) in sorted(per_mod.items())}}
