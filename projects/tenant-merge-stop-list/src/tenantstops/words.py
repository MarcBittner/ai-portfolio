"""A stop in plain words: what stops, for whom, who notices and when, the repair and its check."""

from tenantstops.rules import ROLES


def describe(stop: dict, names: dict) -> dict:
    role, target = stop["role"], stop["target_title"]
    verb = ROLES.get(role, (None, "use"))[1]
    grant = f"the {role} role (a named set of rights)"
    if role.startswith("pg_"):
        grant = f"the database right {role}"
    before = ""
    if stop["target_kind"] == "microsoft.keyvault/vaults":
        before = "First tell the key vault (the locked store) its new directory. "
    if stop["target_kind"] == "microsoft.dbforpostgresql/flexibleservers":
        before = "First switch Microsoft sign-in on the database on again. "
    service = stop["service"]
    what = f"{service} can no longer {verb} {target}"
    check = f"{service} can {verb} {target} again."
    if stop["kind"] == "identity":
        repair = (f"{before}Make a new managed identity (a sign-in that Azure keeps for a program) for {service}, "
                  f"attach it, and give it {grant}.")
    elif stop["kind"] == "app" and stop["unlisted"]:
        program, machine = stop["service_app"], stop.get("machine") or "the unlisted machine"
        what = f"The {program} job on {machine} can no longer {verb} {target}"
        repair = (f"Register {program} anew in Main, give it {grant}, and run the Ansible play that hands the job on "
                  f"{machine} its new sign-in. Name an owner.")
        check = f"Main's sign-in list shows one sign-in by {program} from {machine}."
    elif stop["kind"] == "app" and stop["caller_account"] == stop["account"]:
        repair = f"{before}Register the program anew in Main, give it {grant}, and hand it the new secret."
    elif stop["kind"] == "app":
        home = names.get(stop["caller_account"], "its account")
        repair = (f"{before}Now: let the program's old registration (its entry in the {home} directory) into Main and "
                  f"give it {grant}. Again when {home} moves: register it in Main and hand over a new secret.")
    elif stop["kind"] == "release":
        what = f"No new version of {target} can be released from GitHub"
        repair = (f"Make a sign-in in Main that trusts the release's GitHub environment, give it {grant}, and change "
                  "the two ids in the workflow.")
        check = "One release runs through and succeeds."
    elif stop["kind"] == "people":
        what = f"{service} ({stop['people']} people) can no longer {verb} {target}"
        repair = f"Make the group again in Main and give it {grant}."
        check = "One of them opens it and gets in."
    else:
        what = f"{service} stops working: it runs on a Kubernetes cluster (servers run as one), which cannot move"
        repair = ("Days before: build a new cluster in Main beside the old one, move the app over and send users to "
                  "it. The old one keeps running until then.")
        check = "The new cluster serves a real check-in before the old one is switched off."
    if stop["unlisted"]:
        who = f"Owner: {stop['owner']}. Noticed {stop['notice']}."
        if "invoice" in stop["service_app"]:
            who += " Its name says it sends invoices; if so, none go out that day."
    else:
        who = f"Who notices: {stop['owner']}. When: {stop['notice']}."
    return {"what": what, "who": who, "repair": repair, "check": check}
