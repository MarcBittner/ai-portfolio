import statistics

from gwdetect import data, engine, logs

HELD_OUT_SEEDS = (101, 102, 103, 104, 105, 106)


def score(day: dict, version: int) -> dict:
    events = {e["id"]: e for e in day["events"]}
    alerts = engine.run_all(day["events"], version)
    attacks = {k for k, v in day["truth"].items() if v["label"] == "attack"}
    first = {k: min(e["t"] for e in day["events"] + day["uncollected"] if e.get("inc") == k) for k in attacks}
    tp = fp_decoy = fp_noise = 0
    caught: dict[str, int] = {}
    per_rule: dict[str, dict] = {r["id"]: {"alerts": 0, "tp": 0, "decoy": 0, "noise": 0} for r in engine.rules()}
    for a in alerts:
        lab = data.label(a, events)
        pr = per_rule[a["rule"]]
        pr["alerts"] += 1
        if lab["kind"] == "attack":
            tp += 1
            pr["tp"] += 1
            caught[lab["incident"]] = min(caught.get(lab["incident"], 10**6), a["t"] - first[lab["incident"]])
        elif lab["kind"] == "decoy":
            fp_decoy += 1
            pr["decoy"] += 1
        else:
            fp_noise += 1
            pr["noise"] += 1
    n = len(alerts)
    return {"alerts": n, "tp": tp, "decoy_alerts": fp_decoy, "noise_alerts": fp_noise, "attacks": len(attacks), "detected": len(caught),
            "missed": sorted(attacks - set(caught)), "precision": round(tp / n, 3) if n else 1.0, "recall": round(len(caught) / len(attacks), 3),
            "ttd": sorted(caught.values()), "per_rule": per_rule}


def run() -> dict:
    guided = logs.build()
    held = [logs.build(s, True) for s in HELD_OUT_SEEDS]
    out: dict = {"guided": {}, "held_out": {}, "missed_explained": {}}
    for v in (1, 2):
        g = score(guided, v)
        out["guided"][f"v{v}"] = {**g, "median_ttd": statistics.median(g["ttd"]) if g["ttd"] else None}
        hs = [score(d, v) for d in held]
        tp = sum(h["tp"] for h in hs)
        n = sum(h["alerts"] for h in hs)
        det = sum(h["detected"] for h in hs)
        tot = sum(h["attacks"] for h in hs)
        out["held_out"][f"v{v}"] = {"days": len(hs), "alerts": n, "tp": tp, "decoy_alerts": sum(h["decoy_alerts"] for h in hs),
                                    "noise_alerts": sum(h["noise_alerts"] for h in hs), "attacks": tot, "detected": det,
                                    "precision": round(tp / n, 3) if n else 1.0, "recall": round(det / tot, 3),
                                    "median_ttd": statistics.median(t for h in hs for t in h["ttd"])}
    for k in out["guided"]["v2"]["missed"]:
        t = guided["truth"][k]
        out["missed_explained"][k] = {"title": t["title"], "why": "no rule: its only evidence is in a source that is not collected" if t["rule"] is None else "rule did not fire"}
    g2, h2, g1, h1 = out["guided"]["v2"], out["held_out"]["v2"], out["guided"]["v1"], out["held_out"]["v1"]
    out["gate"] = {"rule": "v2 guided precision >= 0.95 and recall >= 0.9; v2 held-out precision >= 0.8 and recall >= 0.7; v2 precision above v1 on both",
                   "pass": g2["precision"] >= 0.95 and g2["recall"] >= 0.9 and h2["precision"] >= 0.8 and h2["recall"] >= 0.7
                   and g2["precision"] > g1["precision"] and h2["precision"] > h1["precision"]}
    return out
