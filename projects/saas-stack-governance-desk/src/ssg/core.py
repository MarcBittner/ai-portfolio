from collections import defaultdict

SENSITIVE = {"personal", "financial", "credentials"}
MIN_UTILIZATION = 0.5
ENDPOINT = {"device-mgmt", "endpoint-security"}


def validate(apps: list[dict]) -> list[dict]:
    if not isinstance(apps, list) or not apps:
        raise ValueError("registry must be a non-empty list of apps")
    if len(apps) > 200:
        raise ValueError("registry is limited to 200 apps")
    ids = set()
    out = []
    for a in apps:
        if not isinstance(a, dict) or not a.get("id") or not a.get("name"):
            raise ValueError("every app needs id and name")
        if a["id"] in ids:
            raise ValueError(f"duplicate id {a['id']}")
        ids.add(a["id"])
        out.append({"id": str(a["id"]), "name": str(a["name"]), "category": str(a.get("category") or "other"), "owner": a.get("owner") or None,
                    "data": list(a.get("data") or []), "sso": bool(a.get("sso")), "mfa": bool(a.get("mfa")), "seats": max(int(a.get("seats") or 0), 0),
                    "active": max(int(a.get("active") or 0), 0), "cost": max(float(a.get("cost") or 0), 0.0), "dpa": bool(a.get("dpa")),
                    "soc2": bool(a.get("soc2")), "evidence": list(a.get("evidence") or []), "flows": list(a.get("flows") or [])})
    for a in out:
        a["flows"] = [f for f in a["flows"] if f in ids]
    return out


def is_sensitive(a: dict) -> bool:
    return bool(SENSITIVE & set(a["data"]))


def inventory(apps: list[dict]) -> dict:
    gaps = []
    for a in apps:
        if not a["owner"]:
            gaps.append({"app": a["id"], "gap": "no-owner", "text": f"{a['name']} has no named owner."})
        if is_sensitive(a) and not a["sso"]:
            gaps.append({"app": a["id"], "gap": "no-sso", "text": f"{a['name']} holds {'/'.join(sorted(SENSITIVE & set(a['data'])))} data outside single sign-on."})
        if is_sensitive(a) and not a["dpa"]:
            gaps.append({"app": a["id"], "gap": "no-dpa", "text": f"{a['name']} processes sensitive data with no data processing agreement on file."})
        if not a["mfa"]:
            gaps.append({"app": a["id"], "gap": "no-mfa", "text": f"{a['name']} does not enforce multi-factor sign-in."})
    flows = [{"from": a["id"], "to": t, "sensitive": is_sensitive(a)} for a in apps for t in a["flows"]]
    return {"count": len(apps), "owned": sum(1 for a in apps if a["owner"]), "sensitive": sum(1 for a in apps if is_sensitive(a)), "flows": flows, "gaps": gaps}


def rationalize(apps: list[dict]) -> dict:
    by_cat = defaultdict(list)
    for a in apps:
        by_cat[a["category"]].append(a)
    actions = []
    for cat, group in by_cat.items():
        if len(group) < 2:
            continue
        keep = max(group, key=lambda a: (a["soc2"], a["sso"], bool(a["owner"]), a["active"], a["cost"]))
        for a in group:
            if a is keep:
                continue
            overlap_reason = f"overlaps {keep['name']} ({cat}), which has SOC 2 {'on file' if keep['soc2'] else 'not on file'} and {'SSO' if keep['sso'] else 'no SSO'}"
            actions.append({"app": a["id"], "action": "retire", "saves": round(a["cost"]), "migrate_to": keep["id"], "reason": overlap_reason,
                            "users": a["active"]})
    retire_ids = {x["app"] for x in actions}
    for a in apps:
        if a["id"] in retire_ids or a["seats"] == 0 or a["cost"] == 0:
            continue
        util = a["active"] / a["seats"]
        if util < MIN_UTILIZATION:
            saves = round(a["cost"] * (1 - max(util * 1.15, 0.05)))
            actions.append({"app": a["id"], "action": "right-size", "saves": saves, "migrate_to": None,
                            "reason": f"{a['active']} of {a['seats']} seats active ({round(util * 100)}%); reduce to {max(round(a['active'] * 1.15), 1)} seats", "users": a["active"]})
    actions.sort(key=lambda x: -x["saves"])
    rows = [{"app": a["id"], "cost": round(a["cost"]), "cost_per_active": round(a["cost"] / a["active"]) if a["active"] else None,
             "utilization": round(a["active"] / a["seats"], 2) if a["seats"] else None} for a in apps]
    total = sum(a["cost"] for a in apps)
    saves = sum(x["saves"] for x in actions)
    return {"total_cost": round(total), "savings": saves, "savings_pct": round(100 * saves / total, 1) if total else 0.0, "actions": actions, "rows": rows}


CONTROLS = [
    ("CC6.1", "Logical access", "Every in-scope system sits behind single sign-on with MFA",
     lambda apps: [a for a in apps if not (a["sso"] and a["mfa"]) and a["category"] != "finance"], "access-review export from the identity provider"),
    ("CC2.1", "System registry", "Every system has a named owner",
     lambda apps: [a for a in apps if not a["owner"]], "registry export with owners and review date"),
    ("CC9.2", "Vendor management", "Vendors holding sensitive data have a DPA and a SOC 2 report or equivalent",
     lambda apps: [a for a in apps if is_sensitive(a) and not (a["dpa"] and a["soc2"])], "signed DPA and current vendor report per vendor"),
    ("CC6.6", "Endpoint protection", "Managed devices are enrolled and protected",
     lambda apps: [], "device compliance export"),
    ("CC4.1", "Monitoring", "Sensitive systems have review evidence on file",
     lambda apps: [a for a in apps if is_sensitive(a) and not a["evidence"]], "dated review artifact per sensitive system"),
]


def soc2(apps: list[dict]) -> dict:
    out = []
    for cid, title, text, finder, evidence_hint in CONTROLS:
        failing = finder(apps)
        sensitive_with_evidence = [a for a in apps if a["evidence"]]
        if cid == "CC6.6":
            ep = [a for a in apps if a["category"] in ENDPOINT]
            failing = [a for a in ep if not a["evidence"]]
            status = "no-endpoint-system" if not ep else ("evidenced" if not failing else "gap")
        elif failing:
            status = "gap"
        else:
            status = "evidenced" if sensitive_with_evidence else "claimed"
        out.append({"id": cid, "title": title, "text": text, "status": status, "failing": [a["id"] for a in failing], "evidence_needed": evidence_hint})
    credited = sum(1 for c in out if c["status"] == "evidenced")
    return {"controls": out, "credited": credited, "total": len(out)}


def plan(apps: list[dict]) -> list[dict]:
    inv, rat, s2 = inventory(apps), rationalize(apps), soc2(apps)
    items = []
    for c in s2["controls"]:
        if c["status"] in ("gap", "claimed", "no-endpoint-system"):
            items.append({"week": 2 if c["status"] == "gap" else 4, "owner": "it", "text": f"{c['id']} {c['title']}: {c['evidence_needed']}", "apps": c["failing"]})
    for g in inv["gaps"]:
        if g["gap"] == "no-owner":
            items.append({"week": 1, "owner": "it", "text": f"Assign an owner: {g['text']}", "apps": [g["app"]]})
    for x in rat["actions"]:
        if x["action"] == "retire":
            items.append({"week": 6, "owner": "it", "text": f"Retire {x['app']}, move {x['users']} active users to {x['migrate_to']} (saves ${x['saves']:,}/yr)", "apps": [x["app"]]})
    items.sort(key=lambda i: (i["week"], i["text"]))
    return items


def summary(apps: list[dict]) -> str:
    inv, rat, s2 = inventory(apps), rationalize(apps), soc2(apps)
    return (f"{inv['count']} systems, {inv['owned']} with an owner, {inv['sensitive']} holding sensitive data. {len(inv['gaps'])} access and vendor gaps. "
            f"{s2['credited']} of {s2['total']} SOC 2 controls are credited with evidence. Rationalizing the stack saves ${rat['savings']:,} of ${rat['total_cost']:,} "
            f"a year ({rat['savings_pct']}%).")


def assess(apps_raw: list[dict]) -> dict:
    apps = validate(apps_raw)
    return {"apps": apps, "inventory": inventory(apps), "rationalization": rationalize(apps), "soc2": soc2(apps), "plan": plan(apps), "summary": summary(apps)}
