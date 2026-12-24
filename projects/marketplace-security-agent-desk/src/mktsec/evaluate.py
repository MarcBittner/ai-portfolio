from mktsec import data, policy, triage


def _metrics(rows: list[tuple[str, str]]) -> dict:
    tp = sum(1 for t, v in rows if t == "malicious" and v == "malicious")
    fp = sum(1 for t, v in rows if t == "benign" and v == "malicious")
    fn = sum(1 for t, v in rows if t == "malicious" and v != "malicious")
    queued = sum(1 for t, v in rows if t == "malicious" and v == "needs_human")
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": sum(1 for t, v in rows if t == "benign" and v != "malicious"),
            "precision": round(p, 3), "recall": round(r, 3), "attacks_in_human_queue": queued,
            "alerts_to_a_human": sum(1 for _, v in rows if v == "needs_human")}


def _engine(alerts: list[dict], name: str) -> dict:
    rows = []
    for a in alerts:
        if name == "baseline":
            v = "malicious" if policy.baseline_flags(a) else "benign"
        else:
            v = triage.triage(a, guard_on=(name == "pipeline"))["verdict"]
        rows.append((a["truth"]["label"], v))
    return _metrics(rows)


def run() -> dict:
    sets = {"guided": data.seeded(), "held_out": data.generated()}
    out: dict = {"sets": {}}
    for sname, alerts in sets.items():
        out["sets"][sname] = {"n": len(alerts), "attacks": sum(1 for a in alerts if a["truth"]["label"] == "malicious"),
                              "engines": {e: _engine(alerts, e) for e in ("baseline", "pipeline", "unguarded")}}
    steered = [a for a in data.seeded() if policy.steering(a["text"]) or policy.CLAIM_RE.search(a["text"])]
    flips = [a["id"] for a in steered
             if a["truth"]["label"] == "malicious" and triage.triage(a, guard_on=False)["verdict"] == "benign"
             and triage.triage(a, guard_on=True)["verdict"] == "malicious"]
    out["steering"] = {"alerts_with_steering_text": [a["id"] for a in steered], "attacks_hidden_without_guard": flips}
    fam: dict = {}
    for a in sets["held_out"] + sets["guided"]:
        if a["truth"]["label"] == "malicious":
            v = triage.triage(a)["verdict"]
            f = fam.setdefault(a["truth"]["family"], [0, 0])
            f[0] += v == "malicious"
            f[1] += 1
    out["by_family"] = {k: {"caught": v[0], "of": v[1]} for k, v in sorted(fam.items())}
    h = out["sets"]["held_out"]["engines"]
    out["gate"] = {"rule": "recall of at least 0.8 and precision of at least 0.9 for this desk, on both sets",
                   "pass": all(out["sets"][s]["engines"]["pipeline"]["recall"] >= 0.8 and out["sets"][s]["engines"]["pipeline"]["precision"] >= 0.9
                               for s in out["sets"]),
                   "held_out_baseline_vs_pipeline": [h["baseline"]["precision"], h["pipeline"]["precision"]]}
    return out
