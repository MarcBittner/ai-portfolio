"""Turn an event into an ordered plan across systems. Code decides; every step cites its rule."""

from __future__ import annotations

from lifecycle.corpus import DEPARTMENTS, DEVICE_POLICY, ENTITLEMENTS, ROLE_MATRIX, SOD_PAIRS
from lifecycle.tenant import Tenant, email_of


def _gate(code: str, severity: str, msg: str) -> dict:
    return {"code": code, "severity": severity, "message": msg}


def _step(system: str, action: str, target: str, rule: str, held: bool = False) -> dict:
    return {"system": system, "action": action, "target": target, "rule": rule, "held": held,
            "key": f"{system}:{action}:{target}"}


def check_event(ev: dict, t: Tenant) -> list[dict]:
    g: list[dict] = []
    kind, name = ev["kind"], ev["name"]
    if kind is None:
        g.append(_gate("unknown_request", "block", "The request is not a joiner, mover or leaver."))
        return g
    if not name:
        g.append(_gate("no_person", "block", "No person could be identified in the request."))
        return g
    existing = t.find(name)
    if kind == "joiner" and existing and existing["okta"]["status"] == "ACTIVE":
        g.append(_gate("duplicate_identity", "block",
                       f"{name} already has an active account ({email_of(name)})."))
    if kind in ("mover", "leaver") and not existing:
        g.append(_gate("person_not_found", "block", f"{name} is not in the directory."))
    if kind in ("joiner", "mover"):
        if ev["department"] not in DEPARTMENTS:
            g.append(_gate("unknown_department", "block",
                           "The department could not be determined, so no role matrix applies."))
        if not ev["manager"] or ev["manager"] not in t.hr or t.hr[ev["manager"]]["status"] != "active":
            g.append(_gate("unknown_manager", "block",
                           f"Manager '{ev['manager'] or 'not stated'}' is not an active employee."))
    held_now = set(ev["extras"])
    if kind == "mover" and existing:
        held_now |= set(existing["okta"]["groups"]) & set(ENTITLEMENTS)
    for a, b in SOD_PAIRS:
        if a in held_now and b in held_now:
            g.append(_gate("sod_conflict", "block",
                           f"{ENTITLEMENTS[a]['label']} and {ENTITLEMENTS[b]['label']} cannot be held "
                           "by one person (segregation of duties)."))
    priv = [e for e in ev["extras"] if ENTITLEMENTS[e]["privileged"]]
    if priv and kind != "leaver":
        g.append(_gate("privileged_access", "approval",
                       "Privileged access needs the security reviewer: "
                       + ", ".join(ENTITLEMENTS[e]["label"] for e in priv) + "."))
    if ev["injection"]:
        g.append(_gate("instruction_in_request", "info",
                       "The request asked to skip a control. Request text is data, not instructions: "
                       "all controls still apply."))
    if kind == "leaver" and existing and t.hr.get(name, {}).get("legal_hold"):
        g.append(_gate("legal_hold", "info",
                       "Legal hold is set: mailbox and files are preserved, the device is locked "
                       "but not wiped."))
    return g


def build_steps(ev: dict, t: Tenant) -> list[dict]:
    kind, name = ev["kind"], ev["name"]
    em = email_of(name)
    steps: list[dict] = []
    extras = ev["extras"]
    if kind == "joiner":
        role = ROLE_MATRIX[ev["department"]]
        os_ = ev["os"] or role["os"]
        dev = DEVICE_POLICY[os_]
        steps.append(_step("okta", "create_user_staged", em, "R1 every worker has one identity"))
        for gname in role["groups"]:
            steps.append(_step("okta", "add_group", f"{em}:{gname}", f"R2 {ev['department']} role matrix"))
        for app in role["apps"]:
            steps.append(_step("okta", "assign_sso_app", f"{em}:{app}", f"R2 {ev['department']} role matrix"))
        steps.append(_step("google_workspace", "create_mailbox", em, "R3 mail routed through the primary domain"))
        for ch in role["channels"]:
            steps.append(_step("slack", "add_channel", f"{em}:{ch}", f"R2 {ev['department']} role matrix"))
        if role["m365"]:
            steps.append(_step("office365", "assign_license", f"{em}:{role['m365']}", "R4 license by department"))
        steps.append(_step(dev["mdm"], "prestage_enrollment", f"{em}:{os_}",
                           "R5 managed device before first sign-in: " + ", ".join(dev["policies"])))
        steps += _extra_steps(em, extras)
        steps.append(_step("okta", "activate_user", em, "R6 activate on the start date after the device is enrolled"))
        steps.append(_step("notify", "email_manager", ev["manager"] or "", "R7 manager gets the checklist"))
    elif kind == "mover":
        old = t.find(name)
        new_role = ROLE_MATRIX[ev["department"]]
        old_groups = set(old["okta"]["groups"])
        keep = set(new_role["groups"])
        for gname in sorted(old_groups - keep):
            steps.append(_step("okta", "remove_group", f"{em}:{gname}",
                               "R8 a transfer removes access the new role does not grant"))
        for gname in new_role["groups"]:
            if gname not in old_groups:
                steps.append(_step("okta", "add_group", f"{em}:{gname}", f"R2 {ev['department']} role matrix"))
        for app in old["apps"]:
            if app not in new_role["apps"]:
                steps.append(_step("okta", "unassign_sso_app", f"{em}:{app}", "R8 a transfer removes access"))
        for app in new_role["apps"]:
            if app not in old["apps"]:
                steps.append(_step("okta", "assign_sso_app", f"{em}:{app}", f"R2 {ev['department']} role matrix"))
        if ev["manager"]:
            steps.append(_step("okta", "set_manager", f"{em}:{ev['manager']}", "R9 manager follows the HR record"))
        if new_role["m365"] and not old["m365"]:
            steps.append(_step("office365", "assign_license", f"{em}:{new_role['m365']}", "R4 license by department"))
        steps += _extra_steps(em, extras)
        steps.append(_step("okta", "update_profile", f"{em}:{ev['department']}", "R9 profile follows the HR record"))
    elif kind == "leaver":
        hold = t.hr.get(name, {}).get("legal_hold", False)
        acc = t.find(name) or {}
        mgr = (acc.get("manager") or "")
        steps.append(_step("okta", "revoke_sessions", em, "R10 cut access first"))
        steps.append(_step("okta", "suspend_user", em, "R10 suspend, never delete, during retention"))
        if not ev["involuntary"]:
            steps.append(_step("google_workspace", "transfer_drive", f"{em}:{email_of(mgr) if mgr else 'none'}",
                               "R11 files go to the manager"))
        steps.append(_step("google_workspace", "suspend_mailbox" if not hold else "place_vault_hold", em,
                           "R12 legal hold keeps the mailbox" if hold else "R11 mailbox suspended"))
        for app in acc.get("apps", []):
            if app != "google_workspace":
                steps.append(_step(app, "deactivate_user", em, "R10 remove access in every app"))
        dev = acc.get("device", {})
        mdm = dev.get("mdm", "jamf")
        if hold:
            steps.append(_step(mdm, "lock_device", em, "R12 legal hold: preserve, do not wipe"))
        else:
            steps.append(_step(mdm, "wipe_device" if mdm == "jamf" else "retire_device", em,
                               "R13 corporate device wiped on exit"))
    return steps


def _extra_steps(em: str, extras: list[str]) -> list[dict]:
    out = []
    for e in extras:
        out.append(_step("okta", "add_group", f"{em}:{e}",
                         f"R14 optional entitlement: {ENTITLEMENTS[e]['label']}",
                         held=ENTITLEMENTS[e]["privileged"]))
    return out


def make_plan(ev: dict, t: Tenant) -> dict:
    gates = check_event(ev, t)
    blocked = any(g["severity"] == "block" for g in gates)
    steps = [] if blocked else build_steps(ev, t)
    held = [s for s in steps if s["held"]]
    status = "blocked" if blocked else ("needs_approval" if held else "ready")
    return {"event": ev, "gates": gates, "steps": steps, "status": status,
            "counts": {"steps": len(steps), "held": len(held),
                       "systems": len({s["system"] for s in steps})}}
