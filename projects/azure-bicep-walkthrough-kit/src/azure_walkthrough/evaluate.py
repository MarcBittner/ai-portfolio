"""Offline eval: generated templates with injected faults, scored per rule. The generator was written alongside
the rules, so this is a regression guard, not a benchmark."""

from __future__ import annotations

import random
from typing import Any

from . import bicep, ops, review, training, walkthrough
from .samples import Opts, render

FAULTS: dict[str, tuple[str, Any]] = {
    "nsg_open_mgmt": ("nsg", "open_mgmt"), "storage_public_blob": ("public_blob", True), "storage_tls": ("tls", "TLS1_0"),
    "storage_https": ("https_only", False), "storage_lrs_prod": ("sku", "Standard_LRS"), "vm_password_auth": ("password_auth", True),
    "vm_public_ip": ("public_ip", True), "vm_no_zone": ("zone", False), "vm_no_identity": ("identity", False),
    "storage_no_diag": ("diag", False), "no_alert": ("alert", False), "vm_hdd_disk": ("disk", "Standard_LRS"),
    "subnet_small": ("subnet", "10.10.1.0/29"), "iam_privileged_user": ("iam", "user_contributor"),
    "iam_owner_rg": ("iam", "owner_group"), "iam_broad_app": ("iam", "app_ctrl_only"),
}
NEAR_MISS = [{"nsg": "web_open"}, {"nsg": "shadowed"}, {"tls": "TLS1_2", "sku": "Standard_GRS"},
             {"env": "dev", "sku": "Standard_LRS", "disk": "Standard_LRS"}, {"subnet": "10.10.1.0/27"},
             {"iam": "good", "identity": True}]
GATE = 0.95


def generate(n: int, seed: int = 7) -> list[tuple[Opts, set[str]]]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        o = Opts()
        if i < len(NEAR_MISS):
            for k, v in NEAR_MISS[i].items():
                setattr(o, k, v)
            out.append((o, set()))
            continue
        want: set[str] = set()
        iam_pick = None
        for rule, (field, val) in FAULTS.items():
            if rng.random() >= 0.35:
                continue
            if field == "iam":
                if iam_pick is not None:
                    continue
                iam_pick = rule
            setattr(o, field, val)
            want.add(rule)
        out.append((o, want))
    return out


def run(n: int = 80) -> dict[str, Any]:
    counts = {r: {"tp": 0, "fp": 0, "fn": 0} for r in FAULTS}
    parse_fail = walk_gaps = 0
    for opts, want in generate(n):
        tpl = bicep.parse(render(opts))
        got = {f["rule"] for f in review.review(tpl)}
        for rule in FAULTS:
            c = counts[rule]
            c["tp"] += rule in got and rule in want
            c["fp"] += rule in got and rule not in want
            c["fn"] += rule not in got and rule in want
        walks = walkthrough.build(tpl)
        if len(walks) != len(tpl.resources) or any(not w["steps"] for w in walks):
            walk_gaps += 1
        if not training.records(tpl, "eval"):
            parse_fail += 1
    rows = []
    for rule, c in counts.items():
        p = c["tp"] / (c["tp"] + c["fp"]) if c["tp"] + c["fp"] else 1.0
        r = c["tp"] / (c["tp"] + c["fn"]) if c["tp"] + c["fn"] else 1.0
        rows.append({"rule": rule, **c, "precision": round(p, 3), "recall": round(r, 3), "ok": p >= GATE and r >= GATE})
    ts = [ops.effective_inbound(bicep.parse(render(Opts(nsg=m))), ip, 22)["verdict"]
          for m, ip in (("restricted", "10.2.3.4"), ("restricted", "203.0.113.7"), ("open_mgmt", "198.51.100.1"),
                        ("shadowed", "203.0.113.7"))]
    ts_ok = ts == ["allowed", "blocked", "allowed", "blocked"]
    ok = all(r["ok"] for r in rows) and walk_gaps == 0 and parse_fail == 0 and ts_ok
    return {"templates": n, "rules": rows, "walkthrough_gaps": walk_gaps, "empty_records": parse_fail,
            "nsg_evaluator_ok": ts_ok, "gate": GATE, "pass": ok}


def main() -> None:
    r = run()
    print(f"{r['templates']} generated templates, gate {r['gate']}")
    for x in r["rules"]:
        print(f"{x['rule']:22} P {x['precision']:.2f} R {x['recall']:.2f} tp {x['tp']} fp {x['fp']} fn {x['fn']} {'ok' if x['ok'] else 'FAIL'}")
    print(f"walkthrough gaps {r['walkthrough_gaps']}, nsg evaluator ok {r['nsg_evaluator_ok']}, PASS {r['pass']}")
    raise SystemExit(0 if r["pass"] else 1)


if __name__ == "__main__":
    main()
