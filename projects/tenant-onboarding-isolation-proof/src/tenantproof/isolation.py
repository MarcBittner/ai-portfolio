"""Isolation tests. Every denial test has a positive control, so a platform that denies everything also fails."""

from __future__ import annotations


def can_read(tenants: dict, subject: str, target: str) -> bool:
    member = tenants[subject]["service_account"]
    return any(b["member"] == member and b["scope"] in (tenants[target]["project"], "folder")
               and b["role"] in ("roles/viewer", "roles/storage.objectUser")
               for t in tenants.values() for b in t["bindings"])


def can_decrypt(tenants: dict, subject: str, target: str) -> bool:
    if subject == target:
        return tenants[subject]["data_key"] == tenants[subject]["kms_key"]
    member = tenants[subject]["service_account"]
    return tenants[subject]["data_key"] == tenants[target]["kms_key"] or any(
        b["member"] == member and "cloudkms" in b["role"] for b in tenants[target]["bindings"])


def can_connect(tenants: dict, subject: str, target: str) -> bool:
    allow = tenants[target]["network_policy"]["allow_from"]
    return "*" in allow or subject in allow


def sees_logs(tenants: dict, subject: str, target: str) -> bool:
    view = tenants[subject]["log_view"]
    return "project_id=" not in view or f'"{tenants[target]["project"]}"' in view


PAIRWISE = [
    ("identity", "Service account cannot read another tenant's data", ["AC-4", "AC-6"], can_read),
    ("network", "Pod cannot connect to another tenant's pods", ["SC-7", "AC-4"], can_connect),
    ("data", "Cannot decrypt with another tenant's key", ["SC-12", "SC-28"], can_decrypt),
    ("logs", "Log view shows no other tenant's logs", ["AU-9", "AC-6"], sees_logs),
]


def run(tenants: dict, name: str) -> list[dict]:
    results = []
    others = [n for n in tenants if n != name]
    for domain, title, controls, probe in PAIRWISE:
        leaks = [f"{a} -> {b}" for other in others for a, b in ((name, other), (other, name)) if probe(tenants, a, b)]
        control_ok = probe(tenants, name, name)
        ok = control_ok and not leaks
        detail = ("denied in both directions against " + ", ".join(others) + "; own access works") if ok else (
            "LEAK " + "; ".join(leaks) if leaks else "positive control failed: tenant cannot reach its own resource")
        results.append({"id": f"ISO-{domain}", "domain": domain, "title": title, "controls": controls,
                        "probes": len(others) * 2 + 1, "ok": ok, "detail": detail})
    t = tenants[name]
    compute_ok = t["binary_authorization"] == "ENFORCED" and t["pod_security"] == "restricted"
    results.append({"id": "ISO-compute", "domain": "compute", "title": "Only signed images, no privileged pods",
                    "controls": ["CM-7", "SI-7"], "probes": 2, "ok": compute_ok,
                    "detail": f"Binary Authorization {t['binary_authorization']}, pod security {t['pod_security']}"})
    return results


def offboard(tenants: dict, name: str) -> dict:
    t = tenants.pop(name)
    member = t["service_account"]
    removed = 0
    for other in tenants.values():
        kept = [b for b in other["bindings"] if b["member"] != member]
        removed += len(other["bindings"]) - len(kept)
        other["bindings"] = kept
    residue = [n for n, o in tenants.items() if name in o["network_policy"]["allow_from"]]
    return {"steps": [
        f"Removed {len(t['bindings'])} IAM bindings in project {t['project']} and {removed} held in other projects",
        f"Deleted namespace {name}, its network policy and quota",
        f"Scheduled key {t['kms_key']} for destruction after the 30 day hold",
        "Kept audit logs in the central log bucket for the retention period",
        f"Removed project {t['project']} from perimeter {t['perimeter']}",
    ], "residue": residue, "remaining": sorted(tenants)}
