"""Before/after eval harness: field-level exact match, schema-valid rate, repair rounds, cost.

A *config* is (label, provider, max_rounds). The same harness scores a base model and a
fine-tuned adapter served through Ollama/OpenRouter; no adapter exists in this repo, so
``compare`` reports the tuned side as ``not measured`` unless a model is configured.
"""

import json
import os
from pathlib import Path

from structft import finetune
from structft.extract import MAX_ROUNDS, extract

RESULTS = Path(__file__).parent / "data" / "results_offline.json"


def flatten(obj, prefix: str = "") -> dict:
    out: dict = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}{k}."))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}{i}."))
    else:
        out[prefix.rstrip(".")] = obj
    return out


def _same(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, int | float) and isinstance(b, int | float):
        return abs(a - b) < 1e-9
    return a == b


def field_score(gold: dict, pred) -> tuple[int, int]:
    g = flatten(gold)
    p = flatten(pred) if isinstance(pred, dict) else {}
    return sum(k in p and _same(v, p[k]) for k, v in g.items()), len(g)


def run_config(documents: list[dict], label: str, provider: str, max_rounds: int) -> dict:
    n = hit = tot = doc_exact = valid = first = rounds = t_in = t_out = 0
    cost = 0.0
    per_kind: dict[str, list[int]] = {}
    for d in documents:
        r = extract(d["kind"], d["text"], provider, max_rounds)
        h, t = field_score(d["gold"], r["output"])
        n += 1
        hit, tot = hit + h, tot + t
        doc_exact += h == t and r["valid"]
        valid += r["valid"]
        first += r["first_try_valid"]
        rounds += r["repair_rounds"]
        t_in += r["tokens_in"]
        t_out += r["tokens_out"]
        cost += r["cost_usd"]
        pk = per_kind.setdefault(d["kind"], [0, 0])
        pk[0], pk[1] = pk[0] + h, pk[1] + t
    return {
        "label": label, "provider": provider, "max_rounds": max_rounds, "docs": n,
        "field_exact_match": round(hit / tot, 4), "doc_exact_match": round(doc_exact / n, 4),
        "schema_valid_first_try": round(first / n, 4),
        "schema_valid_final": round(valid / n, 4),
        "mean_repair_rounds": round(rounds / n, 3),
        "tokens_in": t_in, "tokens_out": t_out, "cost_usd": round(cost, 6),
        "field_exact_by_kind": {k: round(v[0] / v[1], 4) for k, v in sorted(per_kind.items())},
        "measured": True,
    }


def offline_report(documents: list[dict] | None = None) -> dict:
    documents = documents if documents is not None else finetune.load_eval_docs()
    return {
        "note": ("Offline rows come from a deterministic rule extractor with seeded fault "
                 "injection (a simulation of LLM errors), not from a language model."),
        "docs": len(documents),
        "rows": [
            run_config(documents, "offline, validate only (no repair)", "offline", 0),
            run_config(documents, f"offline, repair loop (max {MAX_ROUNDS})", "offline",
                       MAX_ROUNDS),
        ],
        "lora": {"label": "LoRA adapter", "measured": False,
                 "status": "not measured: no GPU in this repo, no adapter trained"},
    }


def compare(documents: list[dict], base_provider: str = "ollama",
            tuned_model_env: str = "STRUCTFT_TUNED_MODEL") -> dict:
    """Before/after on the same held-out docs. The tuned side needs an Ollama tag in
    STRUCTFT_TUNED_MODEL; without it that row is reported as not measured."""
    base = run_config(documents, "base model, repair loop", base_provider, MAX_ROUNDS)
    tuned_tag = os.environ.get(tuned_model_env)
    if not tuned_tag:
        return {"before": base, "after": {"measured": False,
                                          "status": f"set {tuned_model_env} to measure"}}
    prev = os.environ.get("OLLAMA_MODEL")
    os.environ["OLLAMA_MODEL"] = tuned_tag
    try:
        after = run_config(documents, f"tuned {tuned_tag}, repair loop", "ollama", MAX_ROUNDS)
    finally:
        if prev is None:
            os.environ.pop("OLLAMA_MODEL", None)
        else:
            os.environ["OLLAMA_MODEL"] = prev
    return {"before": base, "after": after}


def write_results() -> dict:
    rep = offline_report()
    RESULTS.write_text(json.dumps(rep, indent=1) + "\n")
    return rep


if __name__ == "__main__":
    print(json.dumps(write_results(), indent=1))
