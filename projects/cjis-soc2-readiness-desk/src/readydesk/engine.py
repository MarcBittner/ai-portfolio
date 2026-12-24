"""Control status from live checks and dated evidence, the gap roadmap, and the actions that change them."""
from __future__ import annotations

from datetime import date

from . import data

QUARTER_WEEKS = 13


def new_state() -> dict:
    return {"users": data.users(), "devices": data.devices(), "evidence": data.evidence(), "log": []}


def _names(state: dict) -> dict:
    return {u["id"]: u["name"] for u in state["users"]}


def exceptions(state: dict, check: str | None) -> list[str]:
    if check is None:
        return []
    names = _names(state)
    staff = [u for u in state["users"] if u["left_days"] is None]
    if check == "mfa":
        return [f"{u['name']} has CJI access without MFA" for u in staff if u["cji"] and not u["mfa"]]
    if check == "leavers":
        return [f"{u['name']} left {u['left_days']} days ago and the account is still active"
                for u in state["users"] if u["left_days"] is not None and u["active"]]
    if check == "review":
        due = ", ".join(u["name"] for u in staff if not u["reviewed"])
        return [f"No access review this quarter for {due}"] if due else []
    if check == "fingerprint":
        return [f"{u['name']} has CJI access with no fingerprint check on file"
                for u in staff if u["cji"] and not u["fingerprint"]]
    if check == "training":
        return [f"{u['name']} last trained {u['training_days']} days ago" for u in staff if u["training_days"] > 365]
    bad = {
        "encryption": (lambda d: not d["encrypted"], "disk not encrypted"),
        "edr": (lambda d: not d["edr"], "endpoint protection not running"),
        "patch": (lambda d: d["patch_days"] > 30, "operating system update overdue"),
        "lock": (lambda d: d["lock_minutes"] > 30, "screen lock set too long"),
    }[check]
    return [f"{d['id']} ({names[d['owner']]}): {bad[1]}" for d in state["devices"] if bad[0](d)]


def age_days(item: dict) -> int:
    return (data.TODAY - date.fromisoformat(item["collected"])).days


def control_rows(state: dict) -> list[dict]:
    rows = []
    for control in data.controls():
        proof = [{**e, "age": age_days(e), "stale": age_days(e) > e["cadence"]}
                 for e in state["evidence"] if e["control"] == control["id"]]
        found = exceptions(state, control["check"]) + [e["finding"] for e in proof if e["finding"]]
        status = "failing" if found else "stale evidence" if any(e["stale"] for e in proof) else "ready"
        rows.append({**control, "status": status, "exceptions": found, "evidence": proof})
    return rows


def summary(rows: list[dict]) -> dict:
    ready = [r for r in rows if r["status"] == "ready"]
    mappings = sum(1 + (r["cjis"] != "none") + 1 for r in rows)
    return {
        "controls": len(rows),
        "ready": len(ready),
        "failing": sum(r["status"] == "failing" for r in rows),
        "stale": sum(r["status"] == "stale evidence" for r in rows),
        "mappings": mappings,
        "evidence": sum(len(r["evidence"]) for r in rows),
        "window": f"{data.WINDOW_START.isoformat()} to {data.WINDOW_END.isoformat()}",
        "days_left": (data.WINDOW_END - data.TODAY).days,
    }


def roadmap(rows: list[dict]) -> list[dict]:
    """Open gaps, highest severity per week of effort first, placed into quarters in that order."""
    gaps = [r for r in rows if r["status"] != "ready"]
    gaps.sort(key=lambda r: (-(r["severity"] * (2 if r["status"] == "failing" else 1)) / r["weeks"], r["id"]))
    out, used = [], 0
    for r in gaps:
        used += r["weeks"]
        quarter = 1 + (used - 1) // QUARTER_WEEKS
        action = r["exceptions"][0] if r["exceptions"] else "Collect fresh evidence: " + r["evidence"][0]["title"].lower()
        out.append({"id": r["id"], "title": r["title"], "owner": r["owner"], "severity": r["severity"],
                    "weeks": r["weeks"], "quarter": f"Q{quarter} 2027", "status": r["status"], "action": action,
                    "frameworks": frameworks(r)})
    return out


def frameworks(control: dict) -> str:
    cjis = "" if control["cjis"] == "none" else f", CJIS {control['cjis']}"
    return f"SOC 2 {control['soc2']}{cjis}, 800-53 {control['nist']}"


ACTIONS = ("require_mfa", "disable", "review_keep", "review_remove_cji", "hold_cji", "train",
           "encrypt", "fix_edr", "patch", "set_lock", "collect")


def act(state: dict, action: str, target: str) -> str:
    """Apply one fix. Raises KeyError for an unknown target and ValueError when the fix does not apply."""
    if action not in ACTIONS:
        raise ValueError("unknown action")
    if action == "collect":
        item = next((e for e in state["evidence"] if e["id"] == target), None)
        if item is None:
            raise KeyError(target)
        if not item["auto"]:
            raise ValueError("This evidence is produced by a person, so it cannot be collected automatically.")
        item["collected"] = data.TODAY.isoformat()
        note = f"Collected {item['id']} again"
    elif action in ("encrypt", "fix_edr", "patch", "set_lock"):
        device = next((d for d in state["devices"] if d["id"] == target), None)
        if device is None:
            raise KeyError(target)
        key, value = {"encrypt": ("encrypted", True), "fix_edr": ("edr", True),
                      "patch": ("patch_days", 0), "set_lock": ("lock_minutes", 15)}[action]
        device[key] = value
        note = f"{device['id']}: {action.replace('_', ' ')}"
    else:
        user = next((u for u in state["users"] if u["id"] == target), None)
        if user is None:
            raise KeyError(target)
        if action == "require_mfa":
            user["mfa"] = True
        elif action == "disable":
            user["active"] = False
            user["reviewed"] = True
        elif action == "train":
            user["training_days"] = 0
        elif action == "review_keep":
            user["reviewed"] = True
        else:
            user["cji"] = False
            user["reviewed"] = True
        note = f"{user['name']}: {action.replace('_', ' ')}"
    state["log"].append(note)
    if all(u["reviewed"] for u in state["users"] if u["left_days"] is None):
        review = next(e for e in state["evidence"] if e["id"] == "E03")
        review["collected"] = data.TODAY.isoformat()
    return note
