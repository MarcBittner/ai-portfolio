"""Configuration drift: live tenant snapshot against the baseline kept as code."""
from itgd.tenant import BASELINE

CLASSES = {
    "D1": ("Policy weakened", "A sign-on policy allows a factor or a device state the baseline forbids."),
    "D2": ("Session too long", "Session lifetime is above the baseline maximum."),
    "D3": ("No owner", "An application or non-human identity has no accountable owner."),
    "D4": ("Provisioning gap", "The baseline requires SCIM provisioning and the live app has it off."),
    "D5": ("Unbounded credential", "A token never expires or outlives the rotation limit."),
    "D6": ("Agent over-scoped", "An AI agent holds scopes outside the read-only agent allowlist."),
}
SEVERITY = {"D1": "high", "D2": "medium", "D3": "medium", "D4": "medium", "D5": "high", "D6": "critical"}
FIX = {
    "D1": "Revert the policy to the baseline value through the change pipeline.",
    "D2": "Set the session lifetime back to the baseline maximum.",
    "D3": "Assign an owning team before the next access review.",
    "D4": "Turn SCIM provisioning back on, then reconcile accounts.",
    "D5": "Rotate the token with an expiry inside the limit.",
    "D6": "Revoke the extra scopes; request them through the approval flow if needed.",
}


def _f(fid: str, cls: str, subject: str, evidence: str) -> dict:
    return {"fid": fid, "cls": cls, "title": CLASSES[cls][0], "severity": SEVERITY[cls], "subject": subject,
            "evidence": evidence, "fix": FIX[cls]}


def detect(live: dict, baseline: dict = BASELINE) -> list[dict]:
    out: list[dict] = []

    def add(cls: str, subject: str, evidence: str) -> None:
        out.append(_f(f"F{len(out) + 1}", cls, subject, evidence))

    for pid, b in baseline["policies"].items():
        cur = live["policies"].get(pid)
        if cur is None:
            continue
        extra = sorted(set(cur["allowed_factors"]) - set(b["allowed_factors"]))
        if extra:
            add("D1", pid, f"factors {extra} allowed; baseline allows {sorted(b['allowed_factors'])}")
        if b["device"] == "managed" and cur["device"] != "managed":
            add("D1", pid, f"device requirement is '{cur['device']}'; baseline is 'managed'")
        if cur["session_minutes"] > b["session_minutes"]:
            add("D2", pid, f"session {cur['session_minutes']} min; baseline maximum {b['session_minutes']} min")
    for app, b in baseline["apps"].items():
        cur = live["apps"].get(app)
        if cur is None:
            continue
        if b.get("owner") and not cur.get("owner"):
            add("D3", f"app:{app}", f"owner empty; baseline owner '{b['owner']}'")
        if b["scim"] and not cur["scim"]:
            add("D4", f"app:{app}", "SCIM provisioning off; baseline requires it")
    rules = baseline["nhi_rules"]
    for name, n in live.get("nhi", {}).items():
        if rules["owner_required"] and not n["owner"]:
            add("D3", f"nhi:{name}", f"{n['kind']} with no owner; scopes {n['scopes']}")
        if n["expires_days"] is None:
            add("D5", f"nhi:{name}", "no expiry")
        elif n["expires_days"] > rules["max_token_days"]:
            add("D5", f"nhi:{name}", f"expires in {n['expires_days']} days; limit {rules['max_token_days']}")
        if n["kind"] == "agent_grant":
            extra = sorted(set(n["scopes"]) - set(rules["agent_scopes_allowed"]))
            if extra:
                add("D6", f"nhi:{name}", f"scopes {extra} are outside the agent allowlist")
    return out


def naive_diff(live: dict, baseline: dict = BASELINE) -> set[tuple[str, str]]:
    """Baseline for the eval: flag any field that differs, exemptions and owner formats included."""
    hits: set[tuple[str, str]] = set()
    for pid, b in baseline["policies"].items():
        for k, v in b.items():
            if live["policies"].get(pid, {}).get(k) != v:
                hits.add((pid, k))
    for app, b in baseline["apps"].items():
        cur = live["apps"].get(app, {})
        for k, v in b.items():
            if cur.get(k) != v:
                hits.add((f"app:{app}", k))
    return hits
