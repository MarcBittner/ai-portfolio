"""Offline eval: does the analyser find the planted problems on farms it was not tuned on?"""

import hashlib
import json

from buildops import analyse, plan, verify
from buildops.farm import generate

DEV_SEEDS = [7, 1, 2, 3]
HELD_OUT = [11, 12, 13, 14]
GATE = {"recall": 0.95, "precision": 0.95, "action_acc": 0.95}


def _score(seed: int) -> dict:
    fm = generate(seed)
    fs = analyse.findings(fm)
    got = {(f["error"], f["attr"], f["value"]): f for f in fs}
    rows, hit = [], 0
    for k in fm.key:
        f = got.get((k["error"], k["attr"], k["value"]))
        ok = f is not None and f["builders"] == k["builders"]
        act = bool(f) and plan.propose(f, fm)["action"] == k["action"]
        hit += ok
        rows.append({"seed": seed, "error": k["error"], "found": ok, "action_ok": act and ok,
                     "blocked_ok": (not f) or plan.propose(f, fm)["blast"]["blocked"]
                     == (len(k["builders"]) / len(fm.builders) * 100 > plan.BLAST_LIMIT_PCT)})
    keys = {(k["error"], k["attr"], k["value"]) for k in fm.key}
    false = [list(g) for g in got if g not in keys]
    return {"rows": rows, "false": false, "hit": hit, "n": len(fm.key), "found": len(fs)}


def _split(seeds: list[int]) -> dict:
    s = [_score(x) for x in seeds]
    n, hit, found = sum(x["n"] for x in s), sum(x["hit"] for x in s), sum(x["found"] for x in s)
    rows = [r for x in s for r in x["rows"]]
    per = {}
    for r in rows:
        c = per.setdefault(r["error"], {"n": 0, "found": 0, "action_ok": 0})
        c["n"] += 1
        c["found"] += r["found"]
        c["action_ok"] += r["action_ok"]
    return {"seeds": seeds, "problems": n, "found_exactly": hit, "findings": found,
            "recall": round(hit / n, 3), "precision": round(hit / found, 3) if found else 0.0,
            "action_acc": round(sum(r["action_ok"] for r in rows) / n, 3),
            "false_findings": [f for x in s for f in x["false"]], "per_class": per,
            "blast_check_ok": all(r["blocked_ok"] for r in rows)}


def _quiet() -> int:
    return sum(len(analyse.findings(generate(s, problems=False))) for s in range(20, 28))


def _drift() -> dict:
    facts = ("NO_SPACE_ON_DEVICE on pool aarch64-darwin. 80 of 95 builds failed on 5 builder(s), "
             "700 builder-minutes lost.")
    good = "80 of 95 builds failed on aarch64-darwin."
    cases = {"wrong number": good.replace("80 of", "70 of"),
             "unknown pool": good.replace("aarch64-darwin", "x86_64-linux"),
             "invented number": good + " About 40 minutes were lost."}
    caught = sum(not verify.check(t, facts)["passed"] for t in cases.values())
    return {"corrupted": len(cases), "caught": caught, "clean_passes": verify.check(good, facts)["passed"]}


def run() -> dict:
    dev, held = _split(DEV_SEEDS), _split(HELD_OUT)
    quiet, drift = _quiet(), _drift()
    gate = (all(s[k] >= v for s in (dev, held) for k, v in GATE.items()) and quiet == 0
            and dev["blast_check_ok"] and held["blast_check_ok"]
            and drift["caught"] == drift["corrupted"] and drift["clean_passes"])
    body = {"dev": dev, "held_out": held, "no_problem_farms_findings": quiet, "drift": drift,
            "gate": GATE, "gate_passed": gate}
    body["digest"] = hashlib.sha1(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12]
    return body


if __name__ == "__main__":
    r = run()
    print(json.dumps({k: v for k, v in r.items() if k not in ("dev", "held_out")}, indent=1))
    for name in ("dev", "held_out"):
        s = r[name]
        print(name, {k: s[k] for k in ("problems", "found_exactly", "recall", "precision", "action_acc",
                                        "false_findings", "blast_check_ok")})
    raise SystemExit(0 if r["gate_passed"] else 1)
