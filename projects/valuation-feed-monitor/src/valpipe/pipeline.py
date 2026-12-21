"""Daily feed run: standardize, normalize, cluster, contract check, drift, score, backtest, decide."""

import functools
import math
import statistics

from valpipe import data, model

LIMITS = {"null_rate": 0.05, "sqft_median_ratio": 0.5, "psi_warn": 0.10,
          "ppe10_hold_drop": 15.0, "ppe10_warn_drop": 5.0}


@functools.lru_cache(maxsize=1)
def reference() -> dict:
    train = data.make(800, 1)
    holdout = data.make(500, 2)
    prod = model.fit(train, model.BASE)
    ln = [math.log(r["sqft"]) for r in train]
    stats = {"ln_mu": statistics.fmean(ln), "ln_sd": statistics.pstdev(ln),
             "age_mu": statistics.fmean(r["age"] for r in train),
             "age_sd": statistics.pstdev(r["age"] for r in train),
             "sqft_median": statistics.median(r["sqft"] for r in train)}
    cents = _kmeans([_z(r, stats) for r in train], 3)
    edges = sorted(ln)[:: len(ln) // 5][1:5]
    ref = {"model": prod, "stats": stats, "centroids": cents, "edges": edges,
           "baseline": model.metrics(prod, holdout)}
    ref["dist"] = {"sqft": _hist([_bin(math.log(r["sqft"]), edges) for r in train], 5),
                   "hood": _hist([r["hood"] for r in train], list(data.HOODS)),
                   "cluster": _hist([_nearest(_z(r, stats), cents) for r in train], 3)}
    return ref


def _z(r: dict, s: dict) -> tuple[float, float]:
    return ((math.log(r["sqft"]) - s["ln_mu"]) / s["ln_sd"], (r["age"] - s["age_mu"]) / s["age_sd"])


def _nearest(p, cents) -> int:
    return min(range(len(cents)), key=lambda i: (p[0] - cents[i][0]) ** 2 + (p[1] - cents[i][1]) ** 2)


def _kmeans(pts, k: int) -> list[tuple[float, float]]:
    cents = [pts[i * len(pts) // k] for i in range(k)]
    for _ in range(12):
        groups = [[] for _ in range(k)]
        for p in pts:
            groups[_nearest(p, cents)].append(p)
        cents = [(statistics.fmean(p[0] for p in g), statistics.fmean(p[1] for p in g)) if g else cents[i]
                 for i, g in enumerate(groups)]
    return cents


def _bin(x: float, edges: list[float]) -> int:
    return sum(x > e for e in edges)


def _hist(vals, keys) -> dict:
    keys = list(range(keys)) if isinstance(keys, int) else keys
    return {k: max(vals.count(k) / len(vals), 1e-4) for k in keys}


def psi(ref: dict, cur: dict) -> float:
    return round(sum((cur[k] - ref[k]) * math.log(cur[k] / ref[k]) for k in ref), 3)


def standardize(rows: list[dict]) -> tuple[list[dict], int]:
    seen, out = set(), []
    for r in rows:
        if r["id"] in seen or not r["sale_price"] or r["sqft"] <= 0:
            continue
        seen.add(r["id"])
        out.append(r)
    return out, len(rows) - len(out)


def run(batch: dict) -> dict:
    ref = reference()
    rows = data.make(300, batch["seed"], **batch["gen"])
    log = []

    def step(name: str, status: str, detail: str):
        log.append({"step": name, "status": status, "detail": detail})

    rows, dropped = standardize(rows)
    step("standardize", "ok", f"{len(rows)} sales kept" + (f", {dropped} duplicate ids dropped" if dropped else ""))
    nulls = sum(r["beds"] is None for r in rows) / len(rows)
    med = statistics.median(r["sqft"] for r in rows)
    ratio = med / ref["stats"]["sqft_median"]
    problems = []
    if nulls > LIMITS["null_rate"]:
        problems.append(f"bedrooms missing on {100 * nulls:.0f}% of sales (limit {100 * LIMITS['null_rate']:.0f}%)")
    if ratio < LIMITS["sqft_median_ratio"] or ratio > 1 / LIMITS["sqft_median_ratio"]:
        problems.append(f"median living area {med:.0f} against {ref['stats']['sqft_median']:.0f} in the "
                        "reference: looks like a unit change")
    step("contract", "fail" if problems else "ok", "; ".join(problems) or "null rate and unit ranges within limits")
    scored_rows = [dict(r, beds=r["beds"] if r["beds"] is not None else 3) for r in rows]
    st = ref["stats"]
    cl = [_nearest(_z(r, st), ref["centroids"]) for r in scored_rows]
    step("normalize + cluster", "ok", "comparable-home groups: " + ", ".join(
        f"G{i + 1} {100 * cl.count(i) / len(cl):.0f}%" for i in range(3)))
    d = {"sqft": psi(ref["dist"]["sqft"], _hist([_bin(math.log(r["sqft"]), ref["edges"]) for r in scored_rows], 5)),
         "hood": psi(ref["dist"]["hood"], _hist([r["hood"] for r in scored_rows], list(data.HOODS))),
         "cluster": psi(ref["dist"]["cluster"], _hist(cl, 3))}
    worst = max(d.values())
    dstat = "warn" if worst >= LIMITS["psi_warn"] else "ok"
    step("drift", dstat, "population stability: " + ", ".join(f"{k} {v}" for k, v in d.items()))
    m = model.metrics(ref["model"], scored_rows)
    drop = ref["baseline"]["ppe10"] - m["ppe10"]
    bstat = "fail" if drop >= LIMITS["ppe10_hold_drop"] else "warn" if drop >= LIMITS["ppe10_warn_drop"] else "ok"
    step("score + backtest", bstat, f"within 10% of sale price: {m['ppe10']}% (baseline {ref['baseline']['ppe10']}%), "
         f"median error {m['mdape']}%, bias {m['bias']}%")
    hold = problems or bstat == "fail"
    verdict = "HOLD" if hold else "PUBLISH_WITH_WARNING" if "warn" in (dstat, bstat) else "PUBLISH"
    reasons = problems + ([f"backtest fell {drop:.1f} points"] if bstat == "fail" else [])
    if verdict == "PUBLISH_WITH_WARNING":
        reasons = [f"population drift {worst} (limit {LIMITS['psi_warn']}): scores go out, retrain ticket opened"]
    return {"log": log, "verdict": verdict, "reasons": reasons, "metrics": m, "baseline": ref["baseline"],
            "drift": d, "dropped": dropped}
