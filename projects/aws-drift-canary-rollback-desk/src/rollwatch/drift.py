from __future__ import annotations

from .estate import INJECTIONS, STATE, live_with

SEV_ORDER = {"high": 0, "medium": 1, "low": 2}
BY_ADDR = {i["addr"]: i for i in INJECTIONS}


class DriftError(ValueError):
    pass


def check(active: list[str]) -> dict:
    known = {i["id"] for i in INJECTIONS}
    bad = [a for a in active if a not in known]
    if bad:
        raise DriftError(f"unknown drift id: {bad[0]}")
    live = live_with(active)
    findings = []
    managed = {r["addr"] for r in STATE}
    for r in STATE:
        diffs = [(k, v, live[r["addr"]].get(k)) for k, v in r["attrs"].items() if live[r["addr"]].get(k) != v]
        if diffs:
            inj = BY_ADDR[r["addr"]]
            findings.append({
                "id": inj["id"], "addr": r["addr"], "kind": "changed", "severity": inj["severity"], "why": inj["why"],
                "action": inj["fix"], "diffs": [{"attr": k, "state": v, "live": lv} for k, v, lv in diffs],
            })
    for addr, attrs in live.items():
        if addr not in managed:
            inj = BY_ADDR[addr]
            findings.append({
                "id": inj["id"], "addr": addr, "kind": "unmanaged", "severity": inj["severity"], "why": inj["why"],
                "action": inj["fix"], "diffs": [{"attr": k, "state": None, "live": v} for k, v in attrs.items()],
            })
    findings.sort(key=lambda f: (SEV_ORDER[f["severity"]], f["addr"]))
    for f in findings:
        f["plan"] = plan_text(f)
    return {"resources": len(live), "managed": len(managed), "findings": findings, "clean": not findings, "plan": "\n\n".join(f["plan"] for f in findings) or "No changes. Your infrastructure matches the configuration."}


def plan_text(f: dict) -> str:
    a = f["addr"]
    if f["kind"] == "unmanaged":
        return f"# {a} exists in AWS but not in state\n# fix: terraform import {a} <id>, then add the resource to the module and tag its owner"
    lines = [f"  # {a} has changed outside Terraform", f"  ~ resource \"{a.split('.')[-2]}\" \"{a.split('.')[-1]}\" {{"]
    for d in f["diffs"]:
        lines.append(f"      ~ {d['attr']} = {d['live']!r} -> {d['state']!r}" if f["action"] == "apply" else f"      ~ {d['attr']} = {d['state']!r} (code) vs {d['live']!r} (live)")
    lines.append("    }")
    if f["action"] == "apply":
        lines.append("  # fix: terraform apply reverts it to the reviewed value")
    else:
        lines.append("  # fix: raise the value in the module (reviewed PR) so apply keeps it; do not apply the old value")
    return "\n".join(lines)
