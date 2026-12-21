"""Drift between the reviewed Terraform configuration and the simulated live estate."""

from __future__ import annotations

from .estate import BY_ADDR, INJECTIONS, STATE, live_with

SEV_ORDER = {"high": 0, "medium": 1, "low": 2}


class DriftError(ValueError):
    pass


def _validate(active: list[str]) -> None:
    known = {i["id"] for i in INJECTIONS}
    bad = [a for a in active if a not in known]
    if bad:
        raise DriftError(f"unknown drift id: {bad[0]}")


def check(active: list[str]) -> dict:
    _validate(active)
    live = live_with(active)
    findings = []
    managed = {r["addr"] for r in STATE}
    for r in STATE:
        live_attrs = live[r["addr"]]
        diffs = [(k, v, live_attrs.get(k)) for k, v in r["attrs"].items() if live_attrs.get(k) != v]
        if diffs:
            inj = BY_ADDR[r["addr"]]
            findings.append({
                "id": inj["id"], "addr": r["addr"], "type": r["type"], "kind": "changed",
                "severity": inj["severity"], "why": inj["why"], "action": inj["fix"],
                "diffs": [{"attr": k, "code": v, "live": lv} for k, v, lv in diffs],
            })
    for addr, attrs in live.items():
        if addr not in managed:
            inj = BY_ADDR[addr]
            findings.append({
                "id": inj["id"], "addr": addr, "type": inj["type"], "kind": "unmanaged",
                "severity": inj["severity"], "why": inj["why"], "action": inj["fix"],
                "diffs": [{"attr": k, "code": None, "live": v} for k, v in attrs.items()],
            })
    findings.sort(key=lambda f: (SEV_ORDER[f["severity"]], f["addr"]))
    for f in findings:
        f["plan"] = plan_text(f)
    return {
        "resources": len(live), "managed": len(managed), "findings": findings,
        "clean": not findings,
        "plan": "\n\n".join(f["plan"] for f in findings) or "No changes. Your infrastructure matches the configuration.",
    }


def plan_text(f: dict) -> str:
    a = f["addr"]
    if f["kind"] == "unmanaged":
        return (
            f"# {a} exists in AWS but not in any state file\n"
            f"# fix: terraform import {a.replace('-', '_').replace('.', '_', 1)} tmp-export-2026, then add the resource to a module "
            "with a public access block, versioning and KMS encryption"
        )
    parts = a.split(".")
    lines = [f"  # {a} has changed outside Terraform", f'  ~ resource "{parts[-2]}" "{parts[-1]}" {{']
    for d in f["diffs"]:
        if f["action"] == "apply":
            lines.append(f"      ~ {d['attr']} = {d['live']!r} -> {d['code']!r}")
        else:
            lines.append(f"      ~ {d['attr']} = {d['code']!r} (code) vs {d['live']!r} (live)")
    lines.append("    }")
    if f["action"] == "apply":
        lines.append("  # fix: terraform apply reverts it to the reviewed value")
    else:
        lines.append("  # fix: write the live value into the module in a reviewed PR; do not let apply silently take it back")
    return "\n".join(lines)
