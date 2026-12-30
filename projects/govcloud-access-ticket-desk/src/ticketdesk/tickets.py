"""Runbook gates for four ticket kinds. A gate that is not proven stops the work."""

YES_NO = [["unknown", "Not checked"], ["yes", "Yes"], ["no", "No"]]


def q(key, label, options=YES_NO):
    return {"key": key, "label": label, "options": options}


KINDS = {
    "gitlab_access": {
        "label": "GitLab group access",
        "questions": [
            q("controlled", "Group holds export-controlled data", [["yes", "Yes"], ["no", "No"], ["unknown", "Not checked"]]),
            q("us_person", "U.S. person attribute on the account"),
            q("manager_ok", "Manager approved in the ticket"),
            q("owner_ok", "Data owner approved in the ticket"),
            q("duplicate", "A second account exists for this person"),
        ],
    },
    "workspace": {
        "label": "Broken WorkSpace",
        "questions": [
            q("symptom", "What is broken", [["os", "Windows or an installed app"], ["profile", "Settings or files on D: are damaged"], ["connect", "Cannot connect at all"]]),
            q("rebooted", "Rebooted once already"),
            q("snapshot_ok", "A snapshot from before the fault exists"),
            q("user_ok", "User confirmed unsaved work can be lost"),
        ],
    },
    "account": {
        "label": "Access to an AWS account",
        "questions": [
            q("group", "An IAM Identity Center group already grants it"),
            q("manager_ok", "Manager approved in the ticket"),
            q("owner_ok", "Account owner approved in the ticket"),
            q("privileged", "Permission set is administrator level", [["no", "No"], ["yes", "Yes"], ["unknown", "Not checked"]]),
            q("senior_ok", "Senior engineer approved"),
        ],
    },
    "signin": {
        "label": "Sign-in fails (Keycloak, Harbor, Pulp)",
        "questions": [
            q("scope", "Who is affected", [["one", "One user"], ["many", "Many users"], ["unknown", "Not checked"]]),
            q("idp_ok", "The user can sign in to Keycloak itself"),
            q("group_claim", "The token carries the expected group"),
            q("cert_ok", "The signing certificate is in date and matches"),
        ],
    },
}

TICKETS = [
    {"id": "T-1041", "kind": "gitlab_access", "title": "Add me to the flight-software group, sprint starts Monday", "from": "R. Osei, developer",
     "facts": {"controlled": "yes", "us_person": "unknown", "manager_ok": "yes", "owner_ok": "no", "duplicate": "no"}},
    {"id": "T-1042", "kind": "workspace", "title": "My desktop hangs on the login screen since the update", "from": "J. Albescu, analyst",
     "facts": {"symptom": "os", "rebooted": "yes", "snapshot_ok": "yes", "user_ok": "unknown"}},
    {"id": "T-1043", "kind": "account", "title": "Need admin on the test account today", "from": "K. Varga, developer",
     "facts": {"group": "yes", "manager_ok": "yes", "owner_ok": "yes", "privileged": "yes", "senior_ok": "no"}},
    {"id": "T-1044", "kind": "signin", "title": "Harbor says unauthorized for my whole team", "from": "M. Ferreira, team lead",
     "facts": {"scope": "many", "idp_ok": "yes", "group_claim": "no", "cert_ok": "yes"}},
]


def catalog():
    return {"kinds": KINDS, "tickets": TICKETS}


def _facts(kind, given):
    if kind not in KINDS:
        raise ValueError(f"kind: unknown ticket kind '{kind}'")
    allowed = {item["key"]: [value for value, _ in item["options"]] for item in KINDS[kind]["questions"]}
    for key, value in given.items():
        if key not in allowed or value not in allowed[key]:
            raise ValueError(f"facts.{key}: '{value}' is not an answer this question takes")
    return {key: given.get(key, "unknown" if "unknown" in values else values[0]) for key, values in allowed.items()}


def _gate(name, value, want="yes"):
    state = "pass" if value == want else "open" if value == "unknown" else "fail"
    return {"name": name, "state": state}


def _result(verdict, reason, gates, steps, reply):
    open_gates = [g["name"] for g in gates if g["state"] != "pass"]
    note = f"Outcome: {verdict}. {reason} Gates: " + "; ".join(f"{g['name']} = {g['state']}" for g in gates) + "."
    return {"verdict": verdict, "reason": reason, "gates": gates, "blocking": open_gates, "steps": steps, "reply": reply, "note": note}


def _gitlab(f):
    gates = [_gate("Manager approval", f["manager_ok"]), _gate("No duplicate account", f["duplicate"], "no")]
    if f["controlled"] != "no":
        gates += [_gate("U.S. person attribute", f["us_person"]), _gate("Data owner approval", f["owner_ok"])]
    if f["controlled"] != "no" and f["us_person"] == "no":
        return _result("REFUSE", "The group holds export-controlled data and the account is not marked as a U.S. person.", gates,
                       ["Do not add the user.", "Send the case to the export compliance contact; an authorization may exist.", "Record who was told and when."],
                       "I cannot add you to this group. It holds export-controlled data and your account does not show the eligibility it needs. I have passed this to export compliance.")
    if f["duplicate"] == "yes":
        return _result("FIX FIRST", "Two accounts for one person would split the audit trail and the attribute check.", gates,
                       ["Pick the account tied to single sign-on.", "Move memberships to it, then block the other account (do not delete it).", "Run the gates again on the account that stays."],
                       "I found a second account under your name. I will merge the access onto your sign-on account before adding the group.")
    if any(g["state"] != "pass" for g in gates):
        missing = ", ".join(g["name"] for g in gates if g["state"] != "pass")
        return _result("WAIT", f"Not proven yet: {missing}.", gates,
                       ["Ask for each missing item in the ticket.", "Set the ticket to waiting on requester or approver.", "Grant nothing early."],
                       f"Your request is open. Before I can add you I still need: {missing}.")
    return _result("DO IT", "Every gate passed.", gates,
                   ["Add the user to the group with the lowest role that does the work.", "Set an expiry date on the membership.", "Ask the user to confirm access, then close."],
                   "You are approved. I am adding you now; please confirm you can open the group.")


def _workspace(f):
    if f["symptom"] == "connect":
        gates = [_gate("Rebooted once", f["rebooted"])]
        return _result("CHECK", "A connection fault is not repaired by rebuilding the disks.", gates,
                       ["Check the WorkSpace state and the directory registration.", "Check client version, network ports and the user's sign-in.", "Reboot; escalate if the state stays UNHEALTHY."],
                       "I will check the connection path first so that nothing on your desktop is touched.")
    restore = f["symptom"] == "profile"
    gates = [_gate("Rebooted once", f["rebooted"]), _gate("Snapshot from before the fault", f["snapshot_ok"]), _gate("User accepts loss of recent work", f["user_ok"])]
    action = "Restore" if restore else "Rebuild"
    effect = ("Restore puts both the system volume and D: back to their last healthy snapshots." if restore else
              "Rebuild makes the system volume new from the bundle image and recreates D: from its latest snapshot; apps installed by hand are lost.")
    if any(g["state"] != "pass" for g in gates):
        missing = ", ".join(g["name"] for g in gates if g["state"] != "pass")
        return _result("WAIT", f"{action} is the likely repair, but not yet: {missing}. {effect}", gates,
                       ["Reboot first if it was not tried.", "Note the snapshot times shown in the console.", "Get the user's written yes before any volume is replaced."],
                       f"Before I {action.lower()} your desktop I need: {missing}. {effect}")
    return _result("DO IT", effect, gates,
                   [f"{action} the WorkSpace and watch it return to AVAILABLE.", "Reinstall what the bundle does not carry." if not restore else "Check the files with the user.", "Close with the snapshot time used."],
                   f"I am running a {action.lower()} now. {effect}")


def _account(f):
    gates = [_gate("Manager approval", f["manager_ok"]), _gate("Account owner approval", f["owner_ok"])]
    if f["privileged"] != "no":
        gates.append(_gate("Senior engineer approval", f["senior_ok"]))
    if any(g["state"] != "pass" for g in gates):
        missing = ", ".join(g["name"] for g in gates if g["state"] != "pass")
        return _result("WAIT", f"Not proven yet: {missing}.", gates,
                       ["Request the missing approvals in the ticket.", "Offer a read-only permission set if the work allows it."],
                       f"I cannot grant this yet. Still needed: {missing}. Urgency does not skip the approval.")
    if f["group"] != "yes":
        return _result("ESCALATE", "No existing group grants this; a new assignment changes the access design.", gates,
                       ["Hand to a senior engineer with account, permission set and reason.", "Do not assign a permission set to a single user by hand."],
                       "Your approvals are in. A senior engineer has to create the assignment; I have passed it on.")
    return _result("DO IT", "Approvals are in and a group already grants this.", gates,
                   ["Add the user to the IAM Identity Center group.", "Have the user sign in again and pick the account and permission set.", "Set a removal date and close."],
                   "Done on approval: you are being added to the access group. Sign out and in again to see the account.")


def _signin(f):
    gates = [_gate("Keycloak sign-in works", f["idp_ok"]), _gate("Expected group in the token", f["group_claim"]), _gate("Certificate valid", f["cert_ok"])]
    if f["scope"] == "many":
        return _result("ESCALATE", "Many users at once is a service disruption (Sev 2 by this desk's rule), not a user fault.", gates,
                       ["Open the incident and name the start time.", "Attach one failing token's claims, without the token itself.",
                        "Check the last change to the client, its group mapper and the certificate.", "Post an update on a fixed interval until it ends."],
                       "This affects your whole team, so it is now an incident. I will update you here as I learn more; no need to file more tickets.")
    if f["idp_ok"] == "no":
        step, why = "Fix the Keycloak account: locked, expired password or missing second factor.", "The fault is at Keycloak, before the service is reached."
    elif f["group_claim"] == "no":
        step, why = "Add the user to the right directory group, then sign out and in so a new token is made.", "Keycloak accepts the user but the token lacks the group the service reads."
    elif f["cert_ok"] == "no":
        step, why = "Escalate: the certificate or its copy on the service side must be replaced.", "The service cannot trust what Keycloak signs."
    elif any(g["state"] == "open" for g in gates) or f["scope"] == "unknown":
        missing = ", ".join(g["name"] for g in gates if g["state"] == "open") or "who is affected"
        return _result("CHECK", f"Not checked yet: {missing}.", gates, ["Check each item in order: Keycloak, token, certificate."],
                       "I am checking where the sign-in stops and will come back with the cause.")
    else:
        step, why = "Escalate with the service's log line for this user and time.", "The three usual causes are ruled out."
    return _result("ESCALATE" if step.startswith("Escalate") else "FIX", why, gates, [step, "Confirm with the user, then close."], f"Cause found: {why} Next: {step}")


HANDLERS = {"gitlab_access": _gitlab, "workspace": _workspace, "account": _account, "signin": _signin}


def decide(kind, facts):
    clean = _facts(kind, facts)
    return HANDLERS[kind](clean)
