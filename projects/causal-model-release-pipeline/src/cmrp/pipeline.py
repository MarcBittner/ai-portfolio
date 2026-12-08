"""One release cycle: data contract, train three models, gate against the champion, register, serve, drift-check."""
import hashlib
import math
import time

import numpy as np

from cmrp import causal, data, models

MIN_ROWS = 200
STAB = 0.85
COVER = (0.75, 0.98)
LATENT_GAIN = 0.05
REGRESS = 1.05
PSI_LIMIT = 0.25
DRIFT_EDGES = 2


def contract(d: dict[str, np.ndarray]) -> list[dict]:
    out = []
    n = len(next(iter(d.values())))
    out.append({"name": "columns", "value": ",".join(sorted(d)), "rule": "exactly the 5 funnel columns", "ok": sorted(d) == sorted(data.COLS)})
    nulls = max(float(np.mean(np.isnan(v))) for v in d.values())
    out.append({"name": "nulls", "value": f"{nulls:.0%}", "rule": "<= 2% per column", "ok": nulls <= 0.02})
    bad = []
    for c, (lo, hi) in data.LIMITS.items():
        v = d[c][~np.isnan(d[c])]
        if len(v) and (v.min() < lo or v.max() > hi):
            bad.append(f"{c} max {v.max():.0f}" if v.max() > hi else f"{c} min {v.min():.0f}")
    out.append({"name": "ranges", "value": ", ".join(bad) or "within limits", "rule": "inside plausible limits", "ok": not bad})
    out.append({"name": "rows", "value": str(n), "rule": ">= 30 rows", "ok": n >= 30})
    return out


def psi(ref: np.ndarray, cur: np.ndarray, bins: int = 10) -> float:
    edges = np.quantile(ref, np.linspace(0, 1, bins + 1)[1:-1])
    a = np.bincount(np.searchsorted(edges, ref), minlength=bins) / len(ref) + 1e-4
    b = np.bincount(np.searchsorted(edges, cur), minlength=bins) / len(cur) + 1e-4
    return float(np.sum((b - a) * np.log(b / a)))


def _matrix(d: dict[str, np.ndarray]) -> np.ndarray:
    return np.column_stack([d[c] for c in data.COLS])


def train(d: dict[str, np.ndarray]) -> dict:
    n = len(d["signups"])
    cut = int(n * 0.75)
    tr = {c: v[:cut] for c, v in d.items()}
    graph = causal.discover(tr)
    edges = causal.edge_set(graph)
    ssm = models.fit_ssm(tr["signups"])
    latent = models.fit_latent(_matrix(tr))
    return {"cut": cut, "graph": graph, "edges": edges, "coefs": causal.fit_sem(edges, tr), "ssm": ssm, "latent": latent,
            "train": tr, "y": d["signups"], "x": _matrix(d),
            "data_hash": hashlib.sha1(np.nan_to_num(_matrix(d)).tobytes()).hexdigest()[:10]}


def holdout(m: dict) -> dict:
    cut = m["cut"]
    s = models.score_ssm(m["ssm"], m["y"][:cut], m["y"][cut:])
    return {"ssm": s, "latent": models.score_latent(m["latent"], m["x"][cut:])}


def gate(cand: dict, champ: dict | None) -> list[dict]:
    h = holdout(cand)
    cut = cand["cut"]
    checks = [
        {"name": "training rows", "value": str(cut), "rule": f">= {MIN_ROWS}", "ok": cut >= MIN_ROWS},
        {"name": "graph stability", "value": f"{cand['graph']['stability']:.2f}", "rule": f">= {STAB} mean bootstrap confidence",
         "ok": cand["graph"]["stability"] >= STAB},
        {"name": "graph size", "value": str(len(cand["edges"])), "rule": ">= 3 edges", "ok": len(cand["edges"]) >= 3},
        {"name": "forecast vs last-value", "value": f"{h['ssm']['rmse']:.1f} vs {h['ssm']['naive_rmse']:.1f}", "rule": "RMSE below naive",
         "ok": h["ssm"]["rmse"] < h["ssm"]["naive_rmse"]},
        {"name": "interval coverage", "value": f"{h['ssm']['coverage']:.0%}", "rule": f"90% interval covers {COVER[0]:.0%}-{COVER[1]:.0%}",
         "ok": COVER[0] <= h["ssm"]["coverage"] <= COVER[1]},
        {"name": "latent predictor gain", "value": f"{h['latent']['gain']:.0%}", "rule": f">= {LATENT_GAIN:.0%} better than persistence",
         "ok": h["latent"]["gain"] >= LATENT_GAIN},
    ]
    if champ:
        xs = cand["x"][cut:]
        ch = models.score_ssm(champ["ssm"], cand["y"][:cut], cand["y"][cut:])
        cl = models.score_latent(champ["latent"], xs)
        checks.append({"name": "forecast vs champion", "value": f"{h['ssm']['rmse']:.1f} vs {ch['rmse']:.1f}", "rule": f"RMSE <= {REGRESS}x champion",
                       "ok": h["ssm"]["rmse"] <= REGRESS * ch["rmse"]})
        checks.append({"name": "latent vs champion", "value": f"{h['latent']['mse']:.2f} vs {cl['mse']:.2f}", "rule": f"error <= {REGRESS}x champion",
                       "ok": h["latent"]["mse"] <= REGRESS * cl["mse"]})
    return checks


def summary(m: dict) -> dict:
    h = holdout(m)
    return {"edges": [{"from": a, "to": b} for a, b in sorted(m["edges"])], "stability": round(m["graph"]["stability"], 3),
            "forecast_rmse": round(h["ssm"]["rmse"], 2), "coverage": round(h["ssm"]["coverage"], 3),
            "latent_gain": round(h["latent"]["gain"], 3), "data_hash": m["data_hash"], "rows": len(m["y"])}


class Session:
    def __init__(self) -> None:
        self.versions: list[dict] = []
        self.champion: int | None = None
        self.runs: list[dict] = []
        self.world = "a"
        self.models: dict[int, dict] = {}

    def champ(self) -> dict | None:
        return self.models.get(self.champion) if self.champion else None

    def run(self, batch: str) -> dict:
        t0 = time.perf_counter()
        b = data.BATCHES[batch]
        d = data.make(batch)
        run = {"id": len(self.runs) + 1, "batch": batch, "blurb": b["blurb"], "stages": []}
        cc = contract(d)
        ok = all(c["ok"] for c in cc)
        run["stages"].append({"name": "ingest + contract", "ok": ok, "checks": cc})
        if not ok:
            run |= {"decision": "blocked", "reason": "data contract failed: " + ", ".join(c["name"] for c in cc if not c["ok"]) + ". Nothing was trained."}
            self.runs.append(run)
            run["ms"] = round((time.perf_counter() - t0) * 1000)
            return run
        m = train(d)
        v = len(self.versions) + 1
        gc = gate(m, self.champ())
        passed = all(c["ok"] for c in gc)
        run["stages"].append({"name": "train (graph, state space, latent)", "ok": True, "summary": summary(m)})
        run["stages"].append({"name": "release gate", "ok": passed, "checks": gc, "against": f"v{self.champion}" if self.champion else "baselines only"})
        rec = {"version": v, "batch": batch, "status": "rejected", "summary": summary(m), "run": run["id"]}
        self.versions.append(rec)
        self.models[v] = m
        if passed:
            if self.champion:
                self.versions[self.champion - 1]["status"] = "retired"
            rec["status"] = "champion"
            self.champion = v
            self.world = b["regime"]
            run |= {"decision": "promoted", "reason": f"All {len(gc)} gate checks passed; v{v} is now serving."}
        else:
            run |= {"decision": "rejected", "reason": "Gate failed: " + ", ".join(c["name"] for c in gc if not c["ok"]) + f". v{v} is kept in the registry as rejected; the champion is unchanged."}
        run["version"] = v
        run["code_verdict"] = "PROMOTE" if passed else "HOLD"
        run["ms"] = round((time.perf_counter() - t0) * 1000)
        self.runs.append(run)
        return run

    def rollback(self) -> dict:
        prev = [v for v in self.versions if v["status"] == "retired"]
        if not prev or self.champion is None:
            return {"ok": False, "reason": "no earlier champion to restore"}
        self.versions[self.champion - 1]["status"] = "rolled back"
        back = prev[-1]
        back["status"] = "champion"
        self.champion = back["version"]
        return {"ok": True, "champion": self.champion}

    def drift(self, batch: str, window: dict[str, np.ndarray] | None = None) -> dict:
        champ = self.champ()
        if not champ:
            return {"error": "no champion yet: run a batch first"}
        d = window or data.make(batch)
        cc = contract(d)
        if not all(c["ok"] for c in cc):
            return {"fired": False, "blocked": True, "reason": "window fails the data contract, so it is not compared", "checks": cc}
        self.world = data.BATCHES[batch]["regime"]
        cols = {c: round(psi(champ["train"][c], d[c]), 3) for c in data.COLS}
        win = causal.discover(d)
        now, old = causal.edge_set(win), champ["edges"]
        flat = lambda s: {frozenset(e) for e in s}  # noqa: E731
        added, removed = sorted(flat(now) - flat(old), key=sorted), sorted(flat(old) - flat(now), key=sorted)
        fired_psi = [c for c, v in cols.items() if v > PSI_LIMIT]
        diff = len(added) + len(removed)
        cut = len(d["signups"]) // 4
        cov = models.score_ssm(champ["ssm"], d["signups"][:cut], d["signups"][cut:])["coverage"]
        fired = diff >= DRIFT_EDGES or bool(fired_psi)
        return {"fired": fired, "psi": cols, "psi_limit": PSI_LIMIT, "psi_columns": fired_psi, "edge_diff": diff, "edge_limit": DRIFT_EDGES,
                "added": [sorted(e) for e in added], "removed": [sorted(e) for e in removed], "champion_interval_coverage": round(cov, 3),
                "reason": ("The champion's graph no longer explains this window: " + f"{len(added)} edge(s) appeared and {len(removed)} vanished."
                           if diff >= DRIFT_EDGES else "Inputs moved." if fired_psi else "Window matches what the champion was trained on.")}

    def effect(self, treat: str, outcome: str, delta: float) -> dict:
        champ = self.champ()
        if not champ:
            return {"error": "no champion yet"}
        est = causal.effect(champ["coefs"], treat, outcome) * delta
        truth = data.true_effect(self.world, treat, outcome) * delta
        return {"champion": f"v{self.champion}", "estimate": round(est, 2), "simulator_truth": round(truth, 2), "world": self.world,
                "error": round(abs(est - truth) / max(abs(truth), 1e-9), 3)}

    def forecast(self) -> dict:
        champ = self.champ()
        if not champ:
            return {"error": "no champion yet"}
        return {"champion": f"v{self.champion}", "points": forecast_points(champ)}


def forecast_points(m: dict) -> list[dict]:
    return [{k: (round(v, 1) if isinstance(v, float) else v) for k, v in p.items()} for p in models.forecast(m["ssm"], m["y"])]


def sd(v: list[float]) -> float:
    return math.sqrt(sum((x - sum(v) / len(v)) ** 2 for x in v) / len(v))
