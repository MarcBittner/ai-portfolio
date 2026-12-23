"""Plan the difference between what HR says and what the apps hold, then apply it step by step.

The plan is always recomputed from the current state, so a repeated webhook or a retry only does what is left."""
from . import data
from .directory import SCIM_PATCH, SCIM_USER

MAX_TRIES = 3


def scim_step(app, action, method, path, body):
    return {"system": app, "label": data.APPS[app], "action": action, "method": method, "path": path, "body": body}


def patch(app, email, action, *ops):
    return scim_step(app, action, "PATCH", f"/Users/{email}", {"schemas": [SCIM_PATCH], "Operations": list(ops)})


def group_op(op, groups):
    return {"op": op, "path": "groups", "value": [{"value": g} for g in sorted(groups)]}


def mac_step(action, command, email, value=None):
    return {"system": "mdm", "label": "Mac management", "action": action, "method": "POST",
            "path": f"/devices/{email}/{command}", "body": value, "command": command, "email": email}


def plan(directory, person):
    email, name = data.email(person["name"]), person["name"]
    steps = []
    if person["status"] == "terminated":
        # Google first: it is the sign-in for the other apps.
        for app in data.APPS:
            u = directory.users[app].get(email)
            if u and u["active"]:
                steps.append(patch(app, email, "Deactivate account (ends sessions)", {"op": "replace", "path": "active", "value": False}))
            if u and u["groups"]:
                steps.append(patch(app, email, f"Remove from {', '.join(sorted(u['groups']))}", group_op("remove", u["groups"])))
        mac = directory.macs.get(email)
        if mac and not mac["locked"]:
            steps.append(mac_step("Lock the Mac", "lock", email))
        return steps
    role = data.ROLES[person["department"]]
    for app in data.APPS:
        u = directory.users[app].get(email)
        if not u:
            steps.append(scim_step(app, "Create account", "POST", "/Users",
                                   {"schemas": [SCIM_USER], "userName": email, "displayName": name, "active": True}))
        have, want = (u["groups"] if u else set()), set(role[app])
        if have - want:
            steps.append(patch(app, email, f"Remove from {', '.join(sorted(have - want))}", group_op("remove", have - want)))
        if want - have:
            steps.append(patch(app, email, f"Add to {', '.join(sorted(want - have))}", group_op("add", want - have)))
    mac = directory.macs.get(email)
    if not mac:
        steps.append(mac_step("Enroll the Mac", "enroll", email, name))
    if not mac or not mac["filevault"]:
        steps.append(mac_step("Apply security profile (disk encryption)", "baseline", email))
    if not mac or mac["macos"] != data.MIN_MACOS:
        steps.append(mac_step(f"Update macOS to {data.MIN_MACOS}", "update_os", email))
    if not mac or set(mac["software"]) != set(role["software"]):
        steps.append(mac_step(f"Install {', '.join(role['software'])}", "install", email, role["software"]))
    return steps


def apply(directory, step):
    tries, notes = 0, []
    while True:
        tries += 1
        if step["system"] == "mdm":
            status, reply = directory.mdm(step["command"], step["email"], step["body"])
        else:
            status, reply = directory.scim(step["system"], step["method"], step["path"], step["body"])
        if status != 429 or tries == MAX_TRIES:
            break
        notes.append("429 rate limited, waited and retried")
    ok = status < 300
    if not ok:
        notes.append(reply.get("detail", "failed"))
    return {**step, "status": status, "ok": ok, "tries": tries, "note": "; ".join(notes)}


def run(directory, person):
    """A system that fails once is skipped for the rest of the run; the others carry on."""
    done, broken = [], set()
    for step in plan(directory, person):
        if step["system"] in broken:
            done.append({**step, "status": None, "ok": False, "tries": 0, "note": "not sent: earlier call to this system failed"})
            continue
        result = apply(directory, step)
        if not result["ok"]:
            broken.add(step["system"])
        done.append(result)
    return done
