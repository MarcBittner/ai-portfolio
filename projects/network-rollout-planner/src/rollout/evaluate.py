"""Offline eval: does the generated plan validate, and is a deliberately injected fault diagnosed with the right cause?

The faults are injected into generated, validated policies by code that does not share logic with the diagnoser.
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

from . import data
from . import diagnose as dg
from . import netmodel as nm
from . import planner as pl
from . import reqs as rq

FLOOR = {"precision": 0.9, "recall": 0.9}
FAULTS = ["route_unapproved", "route_unadvertised", "port_missing", "rule_deleted", "overbroad", "overlap", "tag_missing", "undefined_ref"]
EXPECT = {"route_unapproved": "ROUTE-NOT-APPROVED", "route_unadvertised": "ROUTE-NOT-ADVERTISED", "port_missing": "ACL-PORT-MISSING",
          "rule_deleted": "ACL-NO-RULE", "overbroad": "OVER-BROAD", "overlap": "ROUTE-OVERLAP", "tag_missing": "TAG-MISSING",
          "undefined_ref": "POLICY-UNDEFINED-REF"}


def inject(kind: str, policy: dict, env: dict, reqs: list[dict]):
    p, e = copy.deepcopy(policy), copy.deepcopy(env)
    if kind == "route_unapproved":
        p["autoApprovers"] = {"routes": {}}
        return p, e
    if kind == "route_unadvertised":
        net_ = e["networks"][0]["id"]
        for r in e["routers"].values():
            if r["network"] == net_:
                r["advertise"] = []
        return p, e
    if kind == "port_missing":
        rule = p["acls"][0]
        t, ports = nm.split_dst(rule["dst"][0])
        rule["dst"][0] = f"{t}:{int(ports.split(',')[0]) + 1}"
        return p, e
    if kind == "rule_deleted":
        del p["acls"][0]
        return p, e
    if kind == "overbroad":
        p["acls"].append({"action": "accept", "src": ["*"], "dst": ["*:*"]})
        return p, e
    if kind == "overlap":
        if len(e["networks"]) < 2:
            return None
        for n in e["networks"]:
            for r in e["routers"].values():
                if r["network"] == n["id"]:
                    r["advertise"] = [n["cidr"]]
            p["autoApprovers"]["routes"][n["cidr"]] = ["tag:router"]
        return p, e
    if kind == "tag_missing":
        tag = next((s for r in reqs for s in (r["src"], r["dst"]) if s.startswith("tag:")), None)
        if tag is None:
            return None
        for n in e["nodes"]:
            n["tags"] = [t for t in n["tags"] if t != tag]
        return p, e
    if kind == "undefined_ref":
        tag = next((t for t in p["tagOwners"] if t != "tag:router"), "tag:router")
        del p["tagOwners"][tag]
        return p, e
    raise ValueError(kind)


def run() -> dict:
    cases, gen_cases = [], []
    for cid in data.CUSTOMERS:
        c = data.get(cid)
        reqs = rq.parse(c["requirements"])
        policy, env2, plan = pl.generate(c["env"], reqs)
        v = pl.validate(policy, env2, reqs)
        gen_cases.append({"customer": cid, "passed": v["passed"], "total": v["total"], "ready": v["ready"],
                          "clean_diagnosis": dg.diagnose(policy, env2, reqs, v["probes"]) == []})
        for kind in FAULTS:
            made = inject(kind, policy, env2, reqs)
            if made is None:
                continue
            fp, fe = made
            found = {x["code"] for x in dg.diagnose(fp, fe, reqs)}
            fixed = dg.repair(fp, fe, reqs)
            cases.append({"customer": cid, "fault": kind, "expected": EXPECT[kind], "found": sorted(found), "exact": found == {EXPECT[kind]},
                          "fix_verified": fixed["verified"]})
        if c["current_policy"]:
            found = {x["code"] for s in dg.repair(c["current_policy"], c["env"], reqs)["steps"] for x in s["causes"]}
            want = {"ROUTE-NOT-APPROVED", "ACL-PORT-MISSING", "OVER-BROAD", "ROUTE-OVERLAP"}
            cases.append({"customer": cid, "fault": "as-found", "expected": "+".join(sorted(want)), "found": sorted(found),
                          "exact": found == want, "fix_verified": dg.repair(c["current_policy"], c["env"], reqs)["verified"]})
    per: dict[str, dict] = {}
    for code in dg.CAUSES:
        tp = sum(1 for x in cases if code in x["found"] and code in x["expected"])
        fp_ = sum(1 for x in cases if code in x["found"] and code not in x["expected"])
        fn = sum(1 for x in cases if code not in x["found"] and code in x["expected"])
        per[code] = {"tp": tp, "fp": fp_, "fn": fn, "precision": tp / (tp + fp_) if tp + fp_ else 1.0,
                     "recall": tp / (tp + fn) if tp + fn else 1.0}
    gen_ok = all(g["ready"] and g["clean_diagnosis"] for g in gen_cases)
    fix_ok = all(x["fix_verified"] for x in cases)
    floors = all(m["precision"] >= FLOOR["precision"] and m["recall"] >= FLOOR["recall"] for m in per.values())
    return {"generated": gen_cases, "cases": cases, "per_cause": per, "fix_verified": sum(x["fix_verified"] for x in cases),
            "fix_total": len(cases), "exact": sum(x["exact"] for x in cases), "passed": gen_ok and fix_ok and floors,
            "floor": FLOOR}


def report(res: dict) -> str:
    out = ["# Eval report", "", "Offline, deterministic, no model call. Faults are injected into generated and validated policies.", "",
           "## Generated plans", "", "| customer | probes passed | ready | clean diagnosis |", "|---|---|---|---|"]
    out += [f"| {g['customer']} | {g['passed']}/{g['total']} | {g['ready']} | {g['clean_diagnosis']} |" for g in res["generated"]]
    out += ["", "## Per cause", "", "| cause | tp | fp | fn | precision | recall |", "|---|---|---|---|---|---|"]
    out += [f"| {k} | {m['tp']} | {m['fp']} | {m['fn']} | {m['precision']:.2f} | {m['recall']:.2f} |" for k, m in res["per_cause"].items()]
    out += ["", f"Exact cause set on {res['exact']}/{res['fix_total']} cases; fix re-verified on {res['fix_verified']}/{res['fix_total']}.",
            f"Regression gate: precision and recall at least {FLOOR['precision']} per cause, every fix verified: "
            f"{'PASS' if res['passed'] else 'FAIL'}.", "", "## Cases", "", "| customer | fault | expected | found | exact | fix verified |", "|---|---|---|---|---|---|"]
    out += [f"| {x['customer']} | {x['fault']} | {x['expected']} | {', '.join(x['found']) or '-'} | {x['exact']} | {x['fix_verified']} |"
            for x in res["cases"]]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    r = run()
    text = report(r)
    Path(__file__).resolve().parents[2].joinpath("eval-report.md").write_text(text)
    print(text)
    sys.exit(0 if r["passed"] else 1)
