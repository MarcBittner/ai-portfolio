"""The proof of concept: success criteria agreed first, then benchmarks, verdicts and the two readouts."""
from __future__ import annotations

from dataclasses import asdict

from . import design, sim
from .design import Requirement

SCENARIOS = {
    "neocloud": {"name": "GPU cloud, 512 GPUs", "req": Requirement(512, 400, 64, 1.0, 100, 64),
                 "ask": "Rent training capacity to tenants. InfiniBand quote is on the table; can Ethernet match it?"},
    "enterprise": {"name": "Enterprise AI team, 384 GPUs", "req": Requirement(384, 400, 64, 3.0, 50, 32),
                   "ask": "First cluster. Finance wants fewer spine switches. What does 3:1 oversubscription cost us?"},
    "hyperscale": {"name": "Large training pod, 2048 GPUs", "req": Requirement(2048, 800, 128, 1.0, 300, 128),
                   "ask": "Long runs between halls. Show it survives failed uplinks and many-to-one traffic."},
}

PROFILES = {
    "ecmp": {"name": "Flow-hashed ECMP, ECN only", "spray": False, "pfc": False, "ecn": True},
    "tuned": {"name": "Packet spraying, PFC and ECN", "spray": True, "pfc": True, "ecn": True},
}

DEFAULT_CRITERIA = {"allreduce_min": 0.90, "alltoall_min": 0.80, "failure_min": 0.85,
                    "drops_max_mb": 0.0, "pause_max_pct": 40.0}


def benchmarks(req: Requirement, plan: dict, profile: dict) -> dict:
    senders = 16
    return {
        "allreduce": sim.collective(plan, "ring", profile["spray"]),
        "alltoall": sim.collective(plan, "alltoall", profile["spray"]),
        "failure": sim.collective(plan, "alltoall", profile["spray"], failed_links=1),
        "incast": sim.incast(req, senders, profile["pfc"], profile["ecn"]),
    }


def verdicts(results: dict, criteria: dict) -> list[dict]:
    def row(key, label, measured, target, ok, unit, finding):
        return {"key": key, "label": label, "measured": measured, "target": target, "pass": ok, "unit": unit,
                "finding": None if ok else finding}

    r = results
    return [
        row("allreduce", "All-reduce step runs at line rate", round(100 * r["allreduce"]["efficiency"]),
            round(100 * criteria["allreduce_min"]), r["allreduce"]["efficiency"] >= criteria["allreduce_min"], "%",
            "Flows collide on the same uplinks. Spread traffic per packet or pin rails to one leaf."),
        row("alltoall", "All-to-all holds bandwidth", round(100 * r["alltoall"]["efficiency"]),
            round(100 * criteria["alltoall_min"]), r["alltoall"]["efficiency"] >= criteria["alltoall_min"], "%",
            "Uplink bandwidth is shared unevenly or oversubscribed. Balance per packet or add spines."),
        row("failure", "All-to-all with one uplink down", round(100 * r["failure"]["efficiency"]),
            round(100 * criteria["failure_min"]), r["failure"]["efficiency"] >= criteria["failure_min"], "%",
            "One failed link slows the whole job. Reroute around it and keep spare uplink capacity."),
        row("drops", "No loss in 16-to-1 incast", r["incast"]["dropped_mb"], criteria["drops_max_mb"],
            r["incast"]["dropped_mb"] <= criteria["drops_max_mb"], "MB",
            "RDMA retransmits on loss. Turn on priority flow control with sized headroom."),
        row("pause", "Time paused by flow control", r["incast"]["paused_pct"], criteria["pause_max_pct"],
            r["incast"]["paused_pct"] <= criteria["pause_max_pct"], "%",
            "Pauses spread to other flows. Lower the ECN marking threshold so senders slow first."),
    ]


def run(req: Requirement, criteria: dict | None = None) -> dict:
    crit = {**DEFAULT_CRITERIA, **(criteria or {})}
    plan = design.size(req)
    ll = design.lossless(req)
    profiles = {}
    for key, profile in PROFILES.items():
        results = benchmarks(req, plan, profile)
        rows = verdicts(results, crit)
        profiles[key] = {"name": profile["name"], "results": results, "criteria": rows,
                         "passed": sum(v["pass"] for v in rows), "total": len(rows)}
    return {"requirement": asdict(req), "design": plan, "lossless": ll, "profiles": profiles,
            "readout": readout(req, plan, ll, profiles)}


def readout(req: Requirement, plan: dict, ll: dict, profiles: dict) -> dict:
    best_key = max(profiles, key=lambda k: (profiles[k]["passed"], profiles[k]["results"]["alltoall"]["efficiency"]))
    best, base = profiles[best_key], profiles["ecmp"]
    gain = best["results"]["alltoall"]["efficiency"] - base["results"]["alltoall"]["efficiency"]
    open_items = [f"{v['label']}: {v['finding']}" for v in best["criteria"] if not v["pass"]]
    if not ll["headroom_fits"]:
        open_items.append("PFC headroom takes over half the switch buffer: use deeper buffers or shorter cables.")
    won = best["passed"] == best["total"] and ll["headroom_fits"]
    verdict = "Recommend proceeding" if won else "Do not sign off yet"
    reached = round(100 * best["results"]["alltoall"]["efficiency"])
    head = (f"{verdict}: {best['name']} met {best['passed']} of {best['total']} agreed criteria "
            f"for {plan['gpus']} GPUs.")
    bandwidth = (f"Under all-to-all traffic it delivers {reached}% of line rate, "
                 f"{'+' if gain >= 0 else ''}{round(100 * gain)} points against flow-hashed ECMP.")
    materials = (f"Bill of materials: {plan['leaves']} leaf and {plan['spines']} spine switches, "
                 f"{plan['transceivers']:,} transceivers.")
    executive = [head, bandwidth, materials]
    clos = (f"Rail-optimised two-tier Clos, {plan['downlinks_per_leaf']} down and {plan['uplinks_per_leaf']} up "
            f"per {req.radix}-port leaf, {plan['effective_oversubscription']}:1 effective oversubscription.")
    protocols = f"eBGP underlay with EVPN/VXLAN overlay; RoCEv2 on priority {ll['priority']}."
    thresholds = (f"ECN marks between {ll['ecn_kmin_kb']} and {ll['ecn_kmax_kb']} KB, PFC pauses at "
                  f"{ll['pfc_xoff_kb']} KB, headroom {ll['headroom_bytes_per_port']:,} bytes per port "
                  f"({ll['headroom_total_mb']} of {ll['buffer_mb']} MB).")
    engineering = [clos, protocols, thresholds]
    return {"recommended": best_key, "sign_off": won, "executive": executive, "engineering": engineering,
            "open_items": open_items}


def report_markdown(out: dict) -> str:
    lines = ["# GPU fabric proof of concept report", "", "## Executive summary", ""]
    lines += [f"- {s}" for s in out["readout"]["executive"]]
    lines += ["", "## Architecture", ""] + [f"- {s}" for s in out["readout"]["engineering"]]
    for profile in out["profiles"].values():
        lines += ["", f"## Results: {profile['name']}", "", "| Criterion | Target | Measured | Verdict |",
                  "| --- | --- | --- | --- |"]
        lines += [f"| {v['label']} | {v['target']} {v['unit']} | {v['measured']} {v['unit']} | "
                  f"{'PASS' if v['pass'] else 'FAIL'} |" for v in profile["criteria"]]
    lines += ["", "## Open items for product and engineering", ""]
    lines += [f"- {s}" for s in out["readout"]["open_items"]] or ["- None."]
    lines += ["", "Method: flow-level model with synthetic traffic. Confirm on hardware before purchase."]
    return "\n".join(lines) + "\n"
