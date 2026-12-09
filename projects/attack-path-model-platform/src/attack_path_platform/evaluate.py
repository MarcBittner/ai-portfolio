"""Offline eval with a regression gate: python -m attack_path_platform.evaluate"""

from __future__ import annotations

import json
import sys
from functools import lru_cache

from . import ai, embed, platform, scenarios

# Worded differently from the inventory templates, so retrieval can miss.
HELD_OUT = [
    ("kerberos 88 and ldap 389 open; forest root; smb 445", "domain_controller"),
    ("sysvol and netlogon shares, dns 53", "domain_controller"),
    ("postgres 5432 in prod subnet, nightly backup job", "database"),
    ("mongodb 27017 reachable with no auth", "database"),
    ("mssql listening on 1433, sa account present", "database"),
    ("nginx reverse proxy terminating tls on 443", "web_server"),
    ("tomcat manager app on 8080", "web_server"),
    ("jenkins with open script console", "ci_server"),
    ("gitlab runner holding a registration token", "ci_server"),
    ("user laptop, rdp 3389, windows 11", "workstation"),
    ("office pc exposing winrm 5985", "workstation"),
    ("core switch, snmp community public", "network_device"),
    ("router answering ssh 22 with ios banner", "network_device"),
    ("vpn firewall management page on 4443", "network_device"),
    ("quarterly marketing brochure pdf", "unknown"),
    ("lorem ipsum dolor sit amet", "unknown"),
]


@lru_cache(maxsize=1)
def run() -> dict:
    per: dict[str, list[int]] = {}
    for text, truth in HELD_OUT:
        got = ai.classify(text, use_model=False)["label"]
        row = per.setdefault(truth, [0, 0])
        row[0] += got == truth
        row[1] += 1
    queries = [t for t, y in HELD_OUT if y != "unknown"] + [
        a["text"] for a in embed.corpus(10, seed=99)]
    recall = [ai.index().recall(queries, p) for p in (1, 3, 6, 12)]
    drift = []
    for name, s in scenarios.SCENARIOS.items():
        got = ai.rule_triage(platform.nightly(name))
        drift.append({"scenario": s["title"], "expected": s["truth"], "got": got["verdict"],
                      "change_expected": s["change"], "change_got": got["change"],
                      "ok": got["verdict"] == s["truth"] and got["change"] == s["change"]})
    reg = platform.world()["registry"]
    gate = {v: m["passed"] for v, m in reg.items()}
    total = sum(r[0] for r in per.values()) / sum(r[1] for r in per.values())
    checks = {
        "classification >= 0.85": total >= 0.85,
        "recall@5 at 6 probes >= 0.9": recall[2]["recall_at_5"] >= 0.9,
        "all drift scenarios right": all(d["ok"] for d in drift),
        "release gate: v2 passes, leaky v3 blocked": gate["v2"] and not gate["v3"],
    }
    return {"classes": [{"class": k, "correct": c, "of": n} for k, (c, n) in sorted(per.items())],
            "accuracy": round(total, 3), "recall": recall, "drift": drift,
            "checks": checks, "passed": all(checks.values())}


if __name__ == "__main__":
    out = run()
    print(json.dumps(out, indent=1))
    sys.exit(0 if out["passed"] else 1)
