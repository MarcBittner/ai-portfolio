from __future__ import annotations

import functools

import numpy as np

from . import evalkit, opportunities
from .components import KeywordRules, Net, featurize, timed_proba
from .corpus import CLASSES, SHARED, make_set

K = len(CLASSES)
TEST_N = 480
CHAMPION = {"name": "production v1", "macro_f1": 0.92, "labels": 400}
REGISTRY: list[dict] = [CHAMPION]
LAST: dict = {}


@functools.lru_cache(maxsize=1)
def base_models() -> dict[str, Net]:
    """Pretrained on generic documents (shared cues only): the starting point teams fine-tune instead of rebuilding."""
    texts, y, _ = make_set(1600, seed=11, domain=False)
    X, y = featurize(texts), np.array(y)
    return {
        "linear": Net("base linear", K, 0).fit(X, y, epochs=12, lr=0.02),
        "mlp": Net("base mlp", K, 32, seed=3).fit(X, y, epochs=12, lr=0.005),
    }


@functools.lru_cache(maxsize=1)
def test_set():
    t, y, s = make_set(TEST_N, seed=999, domain=True, scanned_share=0.5)
    return t, featurize(t), np.array(y), np.array(s)


def _train_set(n: int, seed: int):
    t, y, _ = make_set(n, seed=1000 + seed, domain=True, scanned_share=0.5)
    return featurize(t), np.array(y)


def candidates(n: int, seed: int) -> list[dict]:
    X, y = _train_set(n, seed)
    b = base_models()
    lin = Net("linear from scratch", K, 0).fit(X, y, epochs=40, lr=0.02, seed=seed)
    mlp = Net("mlp from scratch", K, 32, seed=seed).fit(X, y, epochs=40, lr=0.005, seed=seed)
    lin_ft = b["linear"].clone("linear fine-tuned").adapt(X, y, epochs=25, lr=0.005, seed=seed)
    mlp_ft = (
        b["mlp"]
        .clone("mlp fine-tuned (encoder frozen)")
        .adapt(X, y, epochs=25, lr=0.003, freeze_encoder=True, seed=seed)
    )
    mlp_full = b["mlp"].clone("mlp fine-tuned (all layers)").adapt(X, y, epochs=30, lr=0.003, seed=seed)
    return [
        {"model": lin, "start": "random init"},
        {"model": mlp, "start": "random init"},
        {"model": lin_ft, "start": "base linear"},
        {"model": mlp_ft, "start": "base mlp"},
        {"model": mlp_full, "start": "base mlp"},
    ]


def run(n_labels: int, seed: int = 0) -> dict:
    texts, Xt, yt, st = test_set()
    rules = KeywordRules([SHARED[c][:4] for c in CLASSES])
    rp, rms = timed_proba(rules.predict_proba, texts)
    rrep = evalkit.evaluate(rp, yt, st, CLASSES)
    prev = CHAMPION["macro_f1"]
    rows = [
        {
            "name": rules.name,
            "kind": "baseline",
            "start": "none",
            "params": rules.n_params(),
            "ms_per_doc": rms,
            "report": rrep,
            "gates": [],
        }
    ]
    models: dict[str, Net] = {}
    for c in candidates(n_labels, seed):
        m = c["model"]
        p, ms = timed_proba(m.predict_proba, Xt)
        rep = evalkit.evaluate(p, yt, st, CLASSES)
        models[m.name] = m
        rows.append(
            {
                "name": m.name,
                "kind": "learned",
                "start": c["start"],
                "params": m.n_params(),
                "ms_per_doc": ms,
                "report": rep,
                "gates": evalkit.gate(rep, rrep["macro_f1"], prev),
                "_proba": p,
            }
        )
    rec = evalkit.recommend(rows)
    pick = next(r for r in rows if r["name"] == rec["name"])
    protos = {r["name"]: r.pop("_proba") for r in rows if "_proba" in r}
    curve = evalkit.routing_curve(protos[rec["name"]], yt)
    LAST.update(model=models[rec["name"]], threshold=evalkit.pick_threshold(curve, 0.97)["threshold"], name=rec["name"])
    REGISTRY.append({"name": rec["name"], "macro_f1": round(pick["report"]["macro_f1"], 3), "labels": n_labels})
    del REGISTRY[1:-7]
    return {
        "n_labels": n_labels,
        "seed": seed,
        "test_documents": TEST_N,
        "rows": rows,
        "recommendation": rec,
        "routing": curve,
        "opportunities": opportunities.rank(curve),
        "model_card": evalkit.model_card(pick, n_labels, TEST_N),
        "registry": REGISTRY[-8:],
    }


def learning_curve(sizes: tuple[int, ...] = (16, 32, 64, 128, 256), seeds: int = 2) -> list[dict]:
    _, Xt, yt, st = test_set()
    b = base_models()
    out = []
    for n in sizes:
        acc = {"scratch": [], "fine-tuned": []}
        for s in range(seeds):
            X, y = _train_set(n, s)
            m = Net("s", K, 32, seed=s).fit(X, y, epochs=40, lr=0.005, seed=s)
            f = b["mlp"].clone("f").adapt(X, y, epochs=30, lr=0.003, seed=s)
            acc["scratch"].append(evalkit.macro_f1(yt, m.predict_proba(Xt).argmax(1), K)[0])
            acc["fine-tuned"].append(evalkit.macro_f1(yt, f.predict_proba(Xt).argmax(1), K)[0])
        out.append({"labels": n, **{k: round(float(np.mean(v)), 3) for k, v in acc.items()}})
    return out
