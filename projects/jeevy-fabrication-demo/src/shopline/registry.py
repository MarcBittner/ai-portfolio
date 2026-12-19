from __future__ import annotations

import json
import time

import numpy as np

from shopline import config, db, features, model
from shopline.ingest import audit

_FRAMES: dict[str, dict] = {}


def _j(o):
    if isinstance(o, np.generic):
        return o.item()
    raise TypeError(type(o).__name__)



def build_dataset(sid: str) -> dict:
    frame, ms, pending = features.build_frame()
    h = features.dataset_hash(frame)
    _FRAMES[h] = frame
    v = db.one("SELECT coalesce(max(version), 0) + 1 AS v FROM datasets WHERE sid=%s", (sid,))["v"]
    with db.conn() as c:
        row = c.execute(
            """INSERT INTO datasets (sid, version, hash, n_rows, n_pos, n_pending, built_ms)
               VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
            (sid, v, h, len(frame["y"]), int(frame["y"].sum()), pending, ms),
        ).fetchone()
        audit(c, sid, "dataset", f"dataset v{v} {h[:10]}: {row['n_rows']} labelled joints, {pending} still awaiting inspection")
    return _ds(row)


def _ds(r: dict) -> dict:
    return {"id": r["id"], "version": r["version"], "hash": r["hash"], "n_rows": r["n_rows"],
            "n_pos": r["n_pos"], "n_pending": r["n_pending"], "built_ms": round(r["built_ms"], 1),
            "features": config.FEATURES}


def list_datasets(sid: str) -> list[dict]:
    return [_ds(r) for r in db.q("SELECT * FROM datasets WHERE sid=%s ORDER BY id DESC", (sid,))]


def _frame_for(ds: dict) -> dict:
    fr = _FRAMES.get(ds["hash"])
    if fr is None:
        fr = features.labelled_frame()
        if features.dataset_hash(fr) != ds["hash"]:
            raise RuntimeError("the history changed under this dataset hash")
        _FRAMES[ds["hash"]] = fr
    return fr


def champion(sid: str) -> dict | None:
    return db.one("SELECT * FROM runs WHERE sid=%s AND status='champion' ORDER BY id DESC LIMIT 1", (sid,))


def _score_fn(run: dict | None):
    if run is None:
        return model.rules_score, "rules-v0"
    m = model.Logit.from_json(run["weights"])
    return m.predict, f"logit-r{run['id']}"


def _evaluate(fr: dict, test: np.ndarray, score) -> dict:
    X, y = fr["X"][test], fr["y"][test]
    s = score(X)
    thr = model.threshold_for_fraction(s)
    flag = model.flagged_metrics(y, s, thr)
    lo, hi = model.bootstrap_auc(y, s)
    res = np.array(fr["result"])[test]
    types = {}
    for t in ("porosity", "lack_of_fusion", "undercut"):
        m = res == t
        types[t] = {"n": int(m.sum()), "caught": int(((s >= thr) & m).sum())}
    st = np.array(fr["station"])[test]
    slices = []
    for name in sorted(set(st)):
        m = st == name
        slices.append({"station": name, "n": int(m.sum()), "positives": int(y[m].sum()),
                       "caught": int(((s >= thr) & m & (y == 1)).sum())})
    return {"auc": model.auc(y, s), "auc_lo": lo, "auc_hi": hi, "n_test": int(test.sum()),
            "n_pos": int(y.sum()), "threshold": thr, "types": types, "slices": slices, **flag}


def train(sid: str, dataset_id: int, split_mode: str, groups: list[str], l2: float) -> dict:
    ds = db.one("SELECT * FROM datasets WHERE id=%s AND sid=%s", (dataset_id, sid))
    if ds is None:
        raise LookupError("build a dataset first")
    ds = _ds(ds)
    feats = [f for g in config.FEATURE_GROUPS if g in groups for f in config.FEATURE_GROUPS[g]]
    if not feats:
        raise ValueError("choose at least one feature group")
    fr = _frame_for(ds)
    tr, te = features.split(fr, split_mode)
    overlap = features.job_overlap(fr, tr, te)
    t0 = time.perf_counter()
    m = model.Logit(feats, l2).fit(fr["X"][tr], fr["y"][tr])
    fit_ms = (time.perf_counter() - t0) * 1000
    cand = _evaluate(fr, te, m.predict)
    champ_run = champion(sid)
    champ_score, champ_name = _score_fn(champ_run)
    champ = _evaluate(fr, te, champ_score)
    tests = model.behaviour_tests(m.predict, fr["X"][te], fr["y"][te], cand["threshold"])
    coverage = ds["n_rows"] / (ds["n_rows"] + ds["n_pending"])
    checks = [
        {"name": "Each job sits wholly in train or wholly in test",
         "detail": f"{overlap} jobs appear on both sides" if overlap else "no job appears on both sides",
         "passed": overlap == 0},
        {"name": "AUC is at least the champion's",
         "detail": f"{cand['auc']:.3f} against {champ['auc']:.3f} ({champ_name})", "passed": cand["auc"] >= champ["auc"]},
        {"name": "Recall among the top 20% flagged beats the champion by 5 points",
         "detail": f"{cand['recall'] * 100:.0f}% against {champ['recall'] * 100:.0f}%",
         "passed": cand["recall"] >= champ["recall"] + 0.05},
        {"name": "Every behavioural test passes",
         "detail": f"{sum(t['passed'] for t in tests)} of {len(tests)} pass", "passed": all(t["passed"] for t in tests)},
        {"name": "Labels cover at least 90% of joints",
         "detail": f"{coverage * 100:.1f}% labelled", "passed": coverage >= 0.9},
    ]
    passed = bool(all(c["passed"] for c in checks))
    params = {"split": split_mode, "groups": groups, "l2": l2, "features": feats}
    metrics = {"candidate": cand, "champion": champ, "champion_name": champ_name, "fit_ms": round(fit_ms, 1),
               "n_train": int(tr.sum()), "job_overlap": overlap}
    with db.conn() as c:
        row = c.execute(
            """INSERT INTO runs (sid, dataset_id, params, weights, metrics, tests, gate, status)
               VALUES (%s,%s,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s::jsonb,%s) RETURNING id""",
            (sid, dataset_id, json.dumps(params), json.dumps(m.to_json()), json.dumps(metrics, default=_j),
             json.dumps(tests, default=_j), json.dumps({"passed": passed, "checks": checks}, default=_j),
             "candidate" if passed else "rejected"),
        ).fetchone()
        audit(c, sid, "train", f"run {row['id']} ({'+'.join(groups)}, {split_mode}): "
                               f"AUC {cand['auc']:.3f}, gate {'passed' if passed else 'blocked'}")
    return get_run(sid, row["id"])


def get_run(sid: str, run_id: int) -> dict:
    r = db.one("SELECT * FROM runs WHERE id=%s AND sid=%s", (run_id, sid))
    if r is None:
        raise LookupError("no such run")
    return {k: r[k] for k in ("id", "dataset_id", "params", "metrics", "tests", "gate", "status")} | {
        "created_at": r["created_at"].isoformat()}


def list_runs(sid: str) -> list[dict]:
    rows = db.q("SELECT id FROM runs WHERE sid=%s ORDER BY id DESC", (sid,))
    return [get_run(sid, r["id"]) for r in rows]


def promote(sid: str, run_id: int) -> dict:
    r = db.one("SELECT * FROM runs WHERE id=%s AND sid=%s", (run_id, sid))
    if r is None:
        raise LookupError("no such run")
    if not r["gate"]["passed"] or r["status"] != "candidate":
        raise PermissionError("the gate has not passed for this run, so it cannot be promoted")
    with db.conn() as c:
        c.execute("UPDATE runs SET status='retired' WHERE sid=%s AND status='champion'", (sid,))
        c.execute("UPDATE runs SET status='champion' WHERE id=%s", (run_id,))
        audit(c, sid, "promote", f"run {run_id} promoted to champion; previous champion retired")
    return get_run(sid, run_id)


def sample_joints(sid: str) -> list[dict]:
    rows = db.q(
        """SELECT j.joint_id, j.station_id, j.welder, j.passes, jb.name AS job, i.result IS DISTINCT FROM 'pass' AS bad
           FROM joints j JOIN jobs jb USING (job_id) JOIN inspections i USING (joint_id)
           ORDER BY md5(j.joint_id || 'pick') LIMIT 400"""
    )
    bad = [r for r in rows if r["bad"]][:5]
    ok = [r for r in rows if not r["bad"]][:5]
    out = sorted(bad + ok, key=lambda r: r["joint_id"])
    return [{k: v for k, v in r.items() if k != "bad"} for r in out]


def score_joint(sid: str, joint_id: str) -> dict:
    fr = features.labelled_frame()
    try:
        i = fr["joint_id"].index(joint_id)
    except ValueError as e:
        raise LookupError("no such labelled joint") from e
    champ = champion(sid)
    x = fr["X"][i:i + 1]
    all_scores = (model.Logit.from_json(champ["weights"]).predict if champ else model.rules_score)(fr["X"])
    thr = model.threshold_for_fraction(all_scores)
    s = float(all_scores[i])
    rank = float((all_scores > s).mean())
    out = {
        "joint_id": joint_id, "model": f"logit-r{champ['id']}" if champ else "rules-v0",
        "score": s, "flag_threshold": thr, "flagged": s >= thr, "percentile_riskier": 1.0 - rank,
        "features": {f: float(v) for f, v in zip(config.FEATURES, x[0], strict=True)},
        "inspection": fr["result"][i], "station": fr["station"][i],
    }
    if champ:
        out["contributions"] = model.Logit.from_json(champ["weights"]).contributions(x[0])
    else:
        out["contributions"] = [{"feature": "gas_dip_frac", "value": float(x[0][config.FEATURES.index("gas_dip_frac")]), "effect": float(x[0][config.FEATURES.index("gas_dip_frac")] / 0.08)},
                                {"feature": "heat_kj_mm", "value": float(x[0][config.FEATURES.index("heat_kj_mm")]), "effect": float(max(0.75 - x[0][config.FEATURES.index("heat_kj_mm")], 0) / 0.2 + max(x[0][config.FEATURES.index("heat_kj_mm")] - 1.6, 0) / 0.3)}]
    return out


_BASE: dict[str, dict] = {}


def station_baseline() -> dict[str, dict]:
    if not _BASE:
        for r in db.q("SELECT station_id, avg(gas_lpm) AS mu, stddev_samp(gas_lpm) AS sd, count(*) AS n "
                      "FROM samples GROUP BY 1"):
            _BASE[r["station_id"]] = {"mu": float(r["mu"]), "sd": float(r["sd"]), "n": r["n"]}
    return _BASE


def live_scores(sid: str) -> list[dict]:
    live = features.live_features(sid)
    if not live:
        return []
    champ = champion(sid)
    predict = model.Logit.from_json(champ["weights"]).predict if champ else model.rules_score
    fr = features.labelled_frame()
    hist = predict(fr["X"])
    thr = model.threshold_for_fraction(hist)
    base = {}
    for st in set(fr["station"]):
        m = np.array(fr["station"]) == st
        base[st] = float((hist[m] >= thr).mean())
    X = np.array([[r[f] for f in config.FEATURES] for r in live])
    s = predict(X)
    dev = [r["joint_id"].split("-", 2)[1] + "-" + r["joint_id"].split("-")[2] for r in live]
    out = {}
    for d, sc in zip(dev, s, strict=True):
        out.setdefault(d, []).append(float(sc >= thr))
    return [{"device": d, "joints": len(v), "flagged_share": sum(v) / len(v), "history_flagged_share": base.get(d, 0.0)}
            for d, v in sorted(out.items())]
