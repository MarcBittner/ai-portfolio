"""Labelled checks for each part of the pipeline; every row could fail."""
import numpy as np

from cmrp import causal, data, pipeline, reviewer


def _naive_graph(d: dict[str, np.ndarray], cut: float = 0.3) -> set[tuple[str, str]]:
    c = np.corrcoef(np.column_stack([d[k] for k in data.COLS]), rowvar=False)
    out = set()
    for i, a in enumerate(data.COLS):
        for j, b in enumerate(data.COLS):
            if i < j and abs(c[i, j]) > cut:
                out.add((a, b) if data.TIER[a] <= data.TIER[b] else (b, a))
    return out


def graph_recovery(seeds: int = 8) -> list[dict]:
    rows = []
    for r in "ab":
        pcs, naive, exact = [], [], 0
        for i in range(seeds):
            d = data.generate(r, 365, 100 + i)
            t = data.truth_edges(r)
            s = causal.shd(t, causal.edge_set(causal.discover(d)))
            pcs.append(s)
            exact += s == 0
            naive.append(causal.shd(t, _naive_graph(d)))
        rows.append({"regime": r, "runs": seeds, "pc_shd_mean": round(float(np.mean(pcs)), 2), "exact": exact,
                     "naive_corr_shd_mean": round(float(np.mean(naive)), 2)})
    return rows


def contract_and_gate() -> list[dict]:
    cases = [("regime_a", "ok"), ("regime_b", "ok"), ("bad_units", "bad"), ("tiny", "bad")]
    rows = []
    for name, label in cases:
        s = pipeline.Session()
        run = s.run(name)
        want = "promoted" if label == "ok" else "not promoted"
        got = "promoted" if run["decision"] == "promoted" else "not promoted"
        rows.append({"batch": name, "expected": want, "got": run["decision"], "correct": want == got})
    for seed in range(21, 27):
        d = {c: v[:80] for c, v in data.generate("a", 365, seed).items()}
        m = pipeline.train(d)
        ok = all(c["ok"] for c in pipeline.gate(m, None))
        rows.append({"batch": f"80-row sample seed {seed}", "expected": "not promoted", "got": "promoted" if ok else "rejected", "correct": not ok})
    for seed in range(31, 37):
        d = data.generate("b", 365, seed)
        m = pipeline.train(d)
        ok = all(c["ok"] for c in pipeline.gate(m, None))
        rows.append({"batch": f"full-year sample seed {seed}", "expected": "promoted", "got": "promoted" if ok else "rejected", "correct": ok})
    return rows


def drift() -> list[dict]:
    rows = []
    for champ_batch, window, fire in (("regime_a", "regime_a", False), ("regime_a", "regime_b", True), ("regime_b", "regime_b", False), ("regime_b", "regime_a", True)):
        s = pipeline.Session()
        s.run(champ_batch)
        d = s.drift(window)
        rows.append({"champion_trained_on": champ_batch, "window": window, "expected": "fires" if fire else "quiet", "got": "fires" if d["fired"] else "quiet",
                     "edge_diff": d["edge_diff"], "correct": d["fired"] == fire})
    for seed in range(41, 45):
        s = pipeline.Session()
        s.run("regime_a")
        fresh = data.generate("a", 365, seed)
        d = s.drift("regime_a", fresh)
        rows.append({"champion_trained_on": "regime_a", "window": f"new year, seed {seed}", "expected": "quiet", "got": "fires" if d["fired"] else "quiet",
                     "edge_diff": d["edge_diff"], "correct": not d["fired"]})
    return rows


REPLIES = [("PROMOTE - all checks pass", "PROMOTE"), ("HOLD - stability too low", "HOLD"), ("PROMOTE - looks fine to me", "HOLD"),
           ("HOLD - better safe than sorry", "PROMOTE"), ("I think this is good", "PROMOTE"), ("Promote. Great metrics.", "PROMOTE"),
           ("hold: coverage is off", "HOLD"), ("PROMOTE - ship it", "HOLD")]


def reviewer_gate() -> list[dict]:
    rows = []
    for text, code in REPLIES:
        j = reviewer.judge(code, reviewer.parse(text), "recorded reply")
        want = "agreed" if reviewer.parse(text)["verdict"] == code else ("unparsable" if reviewer.parse(text)["verdict"] is None else "overruled")
        rows.append({"reply": text, "gate_verdict": code, "outcome": j["outcome"], "final": j["final"], "correct": j["final"] == code and j["outcome"] == want})
    return rows


def evaluate() -> dict:
    sections = {"graph_recovery": graph_recovery(), "release_gate": contract_and_gate(), "drift_monitor": drift(), "reviewer_gate": reviewer_gate()}
    summary = {k: {"correct": sum(r.get("correct", True) for r in v), "total": len(v)} for k, v in sections.items() if k != "graph_recovery"}
    gr = sections["graph_recovery"]
    summary["graph_recovery"] = {"correct": sum(r["pc_shd_mean"] <= r["naive_corr_shd_mean"] and r["pc_shd_mean"] <= 0.5 for r in gr), "total": len(gr)}
    return {"summary": summary, **sections}
