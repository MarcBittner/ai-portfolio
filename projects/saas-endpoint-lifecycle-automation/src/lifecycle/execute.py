"""Apply a plan to the simulated tenant: ordered, idempotent, stops at the first failure, audited."""

from __future__ import annotations

from lifecycle.corpus import DEVICE_POLICY, ENTITLEMENTS, ROLE_MATRIX
from lifecycle.tenant import Tenant, account_for, email_of


class StepFailed(Exception):
    pass


def _effect(t: Tenant, ev: dict, s: dict) -> str:
    kind, name = ev["kind"], ev["name"]
    em = email_of(name)
    act = s["action"]
    arg = s["target"].split(":", 1)[1] if ":" in s["target"] else ""
    acc = t.accounts.get(em)
    if act == "create_user_staged":
        os_ = ev["os"] or ROLE_MATRIX[ev["department"]]["os"]
        acc = account_for(name, ev["department"], os_, [])
        acc.update(manager=ev["manager"], apps=[], channels=[], m365=None, google="none")
        acc["okta"].update(status="STAGED", groups=[], sessions=0)
        acc["device"]["state"] = "none"
        t.accounts[em] = acc
        t.hr[name] = {"dept": ev["department"], "manager": ev["manager"], "os": os_,
                      "status": "pending", "approved_extras": [], "legal_hold": False,
                      "terminated_days_ago": None}
        return "staged"
    if act == "add_group":
        groups = set(acc["okta"]["groups"]) | {arg}
        acc["okta"]["groups"] = sorted(groups)
        if arg in ENTITLEMENTS:
            t.hr[name]["approved_extras"] = sorted(set(t.hr[name]["approved_extras"]) | {arg})
        return f"member of {arg}"
    if act == "remove_group":
        acc["okta"]["groups"] = [g for g in acc["okta"]["groups"] if g != arg]
        if arg in ENTITLEMENTS:
            t.hr[name]["approved_extras"] = [e for e in t.hr[name]["approved_extras"] if e != arg]
        return f"removed from {arg}"
    if act == "assign_sso_app":
        acc["apps"] = sorted(set(acc["apps"]) | {arg})
        return f"SSO assigned {arg}"
    if act == "unassign_sso_app":
        acc["apps"] = [a for a in acc["apps"] if a != arg]
        return f"SSO removed {arg}"
    if act == "create_mailbox":
        acc["google"] = "active"
        return "mailbox created"
    if act == "add_channel":
        acc["channels"] = sorted(set(acc["channels"]) | {arg})
        return f"added to {arg}"
    if act == "assign_license" and kind in ("joiner", "mover"):
        acc["m365"] = arg
        return f"license {arg}"
    if act == "prestage_enrollment":
        acc["device"].update(os=arg, mdm=DEVICE_POLICY[arg]["mdm"], state="prestaged")
        return f"{DEVICE_POLICY[arg]['mdm']} pre-staged with {len(DEVICE_POLICY[arg]['policies'])} policies"
    if act == "activate_user":
        if acc["device"]["state"] not in ("prestaged", "enrolled"):
            raise StepFailed("device is not pre-staged; refusing to activate")
        acc["okta"]["status"] = "ACTIVE"
        acc["okta"]["sessions"] = 0
        acc["device"]["state"] = "enrolled"
        t.hr[name]["status"] = "active"
        return "active"
    if act == "email_manager":
        return "checklist sent"
    if act == "set_manager":
        acc["manager"] = arg
        t.hr[name]["manager"] = arg
        return f"manager {arg}"
    if act == "update_profile":
        acc["dept"] = arg
        t.hr[name]["dept"] = arg
        return f"department {arg}"
    if act == "revoke_sessions":
        acc["okta"]["sessions"] = 0
        return "sessions revoked"
    if act == "suspend_user":
        acc["okta"]["status"] = "SUSPENDED"
        acc["okta"]["groups"] = []
        t.hr[name]["status"] = "terminated"
        return "suspended, groups cleared"
    if act == "transfer_drive":
        acc["drive_owner"] = arg
        return f"files owned by {arg}"
    if act in ("suspend_mailbox", "place_vault_hold"):
        acc["apps"] = [a for a in acc["apps"] if a != "google_workspace"]
        acc["google"] = "suspended" if act == "suspend_mailbox" else "suspended_on_hold"
        return acc["google"]
    if act == "deactivate_user":
        if s["system"] == "office365":
            acc["m365"] = None
        acc["apps"] = [a for a in acc["apps"] if a != s["system"]]
        return f"{s['system']} deactivated"
    if act in ("lock_device", "wipe_device", "retire_device"):
        acc["device"]["state"] = {"lock_device": "locked", "wipe_device": "wiped",
                                  "retire_device": "retired"}[act]
        return acc["device"]["state"]
    return "no-op"


def apply_plan(t: Tenant, plan: dict, approved: bool = False, fail: str | None = None) -> dict:
    if plan["status"] == "blocked":
        t.log("automation", "plan", "refused", plan["event"].get("name") or "?", "blocked by gate")
        return {"status": "refused", "results": []}
    ev = plan["event"]
    results = []
    status = "complete"
    for s in plan["steps"]:
        if s["key"] in t.done:
            results.append({**s, "result": "skipped: already done"})
            continue
        if s["held"] and not approved:
            t.log("automation", s["system"], s["action"], s["target"], "held for approval")
            results.append({**s, "result": "held for approval"})
            status = "partial" if status == "complete" else status
            continue
        if fail and s["system"] == fail:
            t.log("automation", s["system"], s["action"], s["target"], f"FAILED: {fail} unavailable")
            results.append({**s, "result": f"FAILED: {fail} unavailable"})
            status = "failed"
            break
        try:
            res = _effect(t, ev, s)
        except StepFailed as e:
            t.log("automation", s["system"], s["action"], s["target"], f"FAILED: {e}")
            results.append({**s, "result": f"FAILED: {e}"})
            status = "failed"
            break
        t.done.add(s["key"])
        actor = "approver:security" if s["held"] else "automation"
        t.log(actor, s["system"], s["action"], s["target"], res)
        results.append({**s, "result": res})
    return {"status": status, "results": results}


def end_state(t: Tenant, ev: dict) -> list[str]:
    """Deviations from the intended end state; empty means the plan achieved it."""
    bad: list[str] = []
    acc = t.find(ev["name"])
    if acc is None:
        return ["no account"]
    if ev["kind"] == "leaver":
        if acc["okta"]["status"] != "SUSPENDED" or acc["okta"]["sessions"]:
            bad.append("identity still usable")
        if acc["apps"] or acc["m365"]:
            bad.append("app access left")
        if acc["device"]["state"] not in ("locked", "wiped", "retired"):
            bad.append("device not locked")
        if t.hr[ev["name"]]["legal_hold"] and acc["device"]["state"] != "locked":
            bad.append("held device was wiped")
    else:
        role = ROLE_MATRIX[ev["department"]]
        want = set(role["groups"]) | set(t.hr[ev["name"]]["approved_extras"])
        if set(acc["okta"]["groups"]) != want:
            bad.append("groups differ from the role matrix plus approved extras")
        if set(acc["apps"]) != set(role["apps"]):
            bad.append("apps differ from the role matrix")
    return bad
