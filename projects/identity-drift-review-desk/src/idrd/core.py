import csv
import difflib
import hashlib
import io
import json
import re
from pathlib import Path

import hcl2

DATA = Path(__file__).parent / "data"
TENANT = json.loads((DATA / "tenant.json").read_text())
TF_FILES = {p.name: p.read_text() for p in sorted((DATA / "terraform").glob("*.tf"))}


def _clean(value):
    if isinstance(value, str):
        if len(value) > 1 and value[0] == value[-1] == '"':
            return value[1:-1].replace('\\"', '"')
        return value
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, dict):
        return {_clean(k): _clean(v) for k, v in value.items() if not k.startswith("__")}
    return value


def _blocks(files, kind):
    for text in files.values():
        for block in hcl2.loads(text).get(kind, []):
            for rtype, named in block.items():
                if rtype.startswith("__"):
                    continue
                for name, body in named.items():
                    if name.startswith("__"):
                        continue
                    yield _clean(rtype), _clean(name), _clean(body)


def _ref(value):
    return re.sub(r"^\$\{|\}$", "", value).split(".")


def desired(files=TF_FILES):
    """The state the Terraform declares."""
    apps = {name: body["label"] for rtype, name, body in _blocks(files, "data") if rtype == "okta_app"}
    resources = list(_blocks(files, "resource"))
    groups = {name: body["name"] for rtype, name, body in resources if rtype == "okta_group"}
    state = {"members": {}, "app_groups": {}, "rules": {}, "factor_mode": {}, "opal": {}}
    for rtype, _, body in resources:
        if rtype == "okta_group_memberships":
            state["members"][groups[_ref(body["group_id"])[1]]] = body["users"]
        elif rtype == "okta_app_group_assignment":
            app = apps[_ref(body["app_id"])[2]]
            state["app_groups"].setdefault(app, []).append(groups[_ref(body["group_id"])[1]])
        elif rtype == "okta_group_rule":
            attr, wanted = re.match(r'user\.(\w+)=="(.+)"', body["expression_value"]).groups()
            state["rules"][groups[_ref(body["group_assignments"][0])[1]]] = (attr, wanted)
        elif rtype == "okta_app_signon_policy_rule":
            state["factor_mode"][body["name"]] = body["factor_mode"]
        elif rtype == "opal_resource":
            state["opal"][body["name"]] = {k: body[k] for k in ("max_duration_minutes", "reviewer_group")}
    return state


def drift(files=TF_FILES, live=None):
    live = live or TENANT["live"]
    want = desired(files)
    log = TENANT["audit_log"]
    items = []

    def add(key, where, what, code, actual, weakens):
        items.append({"id": key, "where": where, "what": what, "code": code, "live": actual,
                      "weakens": weakens, "why": log.get(key, "")})

    for group, users in live["members"].items():
        for user in users:
            if user not in want["members"].get(group, []):
                add(f"member:{group}:{user}", "Okta group", f"{user} is in {group}", "not a member", "member", True)
    for app in sorted(set(live["app_groups"]) | set(want["app_groups"])):
        have, wanted = live["app_groups"].get(app, []), want["app_groups"].get(app, [])
        for group in have:
            if group not in wanted:
                add(f"app_group:{app}:{group}", "Okta app assignment", f"{app} is assigned to {group}",
                    "not assigned", "assigned", True)
        for group in wanted:
            if group not in have:
                add(f"missing:{app}:{group}", "Okta app assignment", f"{group} is missing {app}",
                    "assigned", "not assigned", False)
    for name, mode in live["factor_mode"].items():
        if mode != want["factor_mode"].get(name):
            add(f"factor:{name}", "Okta sign-on policy", f"{name} factor mode", want["factor_mode"].get(name), mode,
                mode == "1FA")
    for name, actual in live["opal"].items():
        wanted = want["opal"].get(name, {})
        if actual["max_duration_minutes"] != wanted.get("max_duration_minutes"):
            add(f"opal:{name}", "Opal resource", f"{name} longest grant",
                f"{wanted['max_duration_minutes']} min",
                f"{actual['max_duration_minutes']} min" if actual["max_duration_minutes"] else "no limit",
                actual["max_duration_minutes"] == 0 or actual["max_duration_minutes"] > wanted["max_duration_minutes"])
    return items


def _edit_block(text, header, change):
    start = text.index(header)
    end = text.index("\n}", start) + 2
    return text[:start] + change(text[start:end]) + text[end:]


def _label(value):
    return re.sub(r"\W", "_", value.lower())


def adopt(files, key):
    """Rewrite the Terraform so it matches the live setting named by the drift item."""
    kind, *rest = key.split(":")
    files = dict(files)
    okta = files["okta.tf"]
    if kind == "member":
        group, user = rest
        okta = _edit_block(okta, f'resource "okta_group_memberships" "{_label(group)}"',
                           lambda b: re.sub(r"(users\s*=\s*\[[^\]]*)\]", rf'\1, "{user}"]', b))
    elif kind == "app_group":
        app, group = rest
        okta += (f'\nresource "okta_app_group_assignment" "{_label(app)}_{_label(group)}" {{\n'
                 f"  app_id   = data.okta_app.{_label(app)}.id\n"
                 f"  group_id = okta_group.{_label(group)}.id\n}}\n")
    elif kind == "missing":
        app, group = rest
        header = f'resource "okta_app_group_assignment" "{_label(app).replace("_workspace", "")}_{_label(group)}"'
        okta = _edit_block(okta, header, lambda b: "").replace("\n\n\n", "\n\n")
    elif kind == "factor":
        name = rest[0]
        mode = TENANT["live"]["factor_mode"][name]
        okta = _edit_block(okta, f'resource "okta_app_signon_policy_rule" "{name.removesuffix("-signon")}"',
                           lambda b: re.sub(r'(factor_mode\s*=\s*)"\w+"', rf'\1"{mode}"', b))
    elif kind == "opal":
        name = rest[0]
        minutes = TENANT["live"]["opal"][name]["max_duration_minutes"]
        label = _label(name.removeprefix("prod-"))
        files["opal.tf"] = _edit_block(files["opal.tf"], f'resource "opal_resource" "{label}"',
                                       lambda b: re.sub(r"(max_duration_minutes\s*=\s*)\d+", rf"\g<1>{minutes}", b))
    files["okta.tf"] = okta
    return files


def pull_request(choices):
    """choices: drift id -> 'revert' (keep the code) or 'adopt' (change the code)."""
    open_items = {i["id"]: i for i in drift()}
    unknown = set(choices) - set(open_items)
    if unknown:
        raise ValueError(f"no such drift item: {', '.join(sorted(unknown))}")
    if not choices:
        raise ValueError("decide at least one item first")
    files = dict(TF_FILES)
    for key, choice in choices.items():
        if choice == "adopt":
            files = adopt(files, key)
        elif choice != "revert":
            raise ValueError("choice must be revert or adopt")
    diff = "".join(
        "".join(difflib.unified_diff(TF_FILES[n].splitlines(True), files[n].splitlines(True),
                                     f"a/terraform/{n}", f"b/terraform/{n}"))
        for n in files if files[n] != TF_FILES[n])
    still = {i["id"] for i in drift(files)}
    lines = ["## Drift found outside Terraform", ""]
    for key, choice in choices.items():
        item = open_items[key]
        action = ("apply restores the code value" if choice == "revert" else "code changed to match live")
        flag = " **Weakens a control: needs a second reviewer.**" if choice == "adopt" and item["weakens"] else ""
        lines.append(f"- {item['what']}: {action}.{flag}")
    left = len(open_items) - len(choices)
    if left:
        lines += ["", f"{left} item(s) not decided yet."]
    reverted = sum(c == "revert" for c in choices.values())
    return {
        "title": f"identity: reconcile {len(choices)} drift item(s)",
        "body": "\n".join(lines),
        "diff": diff,
        "apply_changes": reverted,
        "second_reviewer": any(c == "adopt" and open_items[k]["weakens"] for k, c in choices.items()),
        "verified": all((k not in still) == (c == "adopt") for k, c in choices.items()),
    }


def _groups_for(profile):
    return [g for g, (attr, wanted) in desired()["rules"].items() if profile.get(attr) == wanted]


def _apps_for(groups):
    assigned = desired()["app_groups"]
    return [a for a in TENANT["apps"] if set(assigned.get(a, [])) & set(groups)]


def _event(event_id):
    for event in TENANT["events"]:
        if event["id"] == event_id:
            return event
    raise ValueError("no such event")


def plan(event_id):
    event = _event(event_id)
    before = _groups_for(event.get("from", {}))
    after = _groups_for(event.get("to", {}))
    had, will = _apps_for(before), _apps_for(after)
    steps = []

    def step(system, action, manual=False):
        steps.append({"id": f"{event_id}-{len(steps) + 1}", "system": system, "action": action, "manual": manual})

    if event["type"] == "leaver":
        step("Okta", "Suspend the account and end every session")
        step("Okta", "Reset MFA factors")
    elif event["type"] == "joiner":
        step("Okta", "Create the account from the HR record and require MFA enrolment")
    for group in after:
        if group not in before:
            step("Okta", f"Add to group {group} (group rule)")
    for group in before:
        if group not in after:
            step("Okta", f"Remove from group {group}")
    for app in TENANT["apps"]:
        mode = TENANT["apps"][app]["provisioning"]
        gained, lost = app in will and app not in had, app in had and app not in will
        if not gained and not lost:
            continue
        verb = "Create account" if gained else "Deactivate account"
        if mode == "manual":
            step(app, f"{verb} by hand (no SCIM): open a ticket", True)
        else:
            step(app, f"{verb} through {mode}")
    if event.get("laptop"):
        step("Jamf / Snipe-IT", event["laptop"], True)
    return {"event": event, "groups_before": before, "groups_after": after, "steps": steps}


def verify(event_id, done):
    """Manual steps stay open until someone ticks them; automatic ones are assumed to have run."""
    planned = plan(event_id)
    open_steps = [s for s in planned["steps"] if s["manual"] and s["id"] not in done]
    return {"closed": not open_steps, "open": open_steps}


def flags(row):
    found = []
    if row["status"] != "active":
        found.append(row["status"])
    if row["last_used_days"] > 90:
        found.append(f"unused {row['last_used_days']} days")
    if row["granted_by"] == "console":
        found.append("no request or code behind it")
    if "admin" in row["role"] or "owner" in row["role"]:
        found.append("privileged")
    return found


def review_rows():
    return [{**r, "flags": flags(r)} for r in TENANT["review"]]


def population_hash():
    return hashlib.sha256(json.dumps(TENANT["review"], sort_keys=True).encode()).hexdigest()


def check_decision(row, reviewer, decision, note):
    if reviewer not in TENANT["reviewers"]:
        raise ValueError("unknown reviewer")
    if decision not in ("keep", "revoke"):
        raise ValueError("decision must be keep or revoke")
    if reviewer == row["user"]:
        raise ValueError(f"{row['id']}: {reviewer} cannot certify their own access")
    risky = [f for f in row["flags"] if f != "privileged"]
    if decision == "keep" and risky and not note.strip():
        raise ValueError(f"{row['id']}: keeping {row['user']} ({', '.join(risky)}) needs a written reason")


def evidence(decisions):
    """decisions: row id -> {reviewer, decision, note}. Every row must be decided."""
    rows = review_rows()
    missing = [r["id"] for r in rows if r["id"] not in decisions]
    if missing:
        raise ValueError(f"{len(missing)} of {len(rows)} rows are not decided: {', '.join(missing)}")
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["row", "user", "app", "role", "granted_by", "flags", "reviewer", "decision", "reason"])
    revoke = []
    for row in rows:
        d = decisions[row["id"]]
        check_decision(row, d["reviewer"], d["decision"], d.get("note", ""))
        note = d.get("note", "")
        if note[:1] in ("=", "+", "-", "@"):
            note = "'" + note
        writer.writerow([row["id"], row["user"], row["app"], row["role"], row["granted_by"],
                         "; ".join(row["flags"]), d["reviewer"], d["decision"], note])
        if d["decision"] == "revoke":
            revoke.append(f"Remove {row['user']} from {row['app']} ({row['role']})")
    return {"rows": len(rows), "population_sha256": population_hash(), "revocations": revoke, "csv": out.getvalue()}
