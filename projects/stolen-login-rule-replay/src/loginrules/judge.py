"""Would a rule have stopped this theft, and from which minute?

Each answer comes from three questions asked of the policy file: does it cover this account, program and
device; at which point does it act (sign-in, token renewal, inside the session); was its signal there yet.
"""

from .data import load

RULES = ("key", "risk", "bind", "seal")
PHISHING_RESISTANT = "00000000-0000-0000-0000-000000000004"
EMERGENCY_ACCOUNTS = tuple(load("policies/seal.json")["conditions"]["users"]["includeUsers"])
PHISHABLE = {"phone_prompt", "password_only"}
# Microsoft's continuous access evaluation table: Outlook re-checks a running session; Office in a browser and
# the file-sync program do not re-check SharePoint.
LISTENS_FOR_USER_RISK = {"exchange", "teams"}
PROPAGATION = 15
TOKEN_LIFE = (60, 90)
APP_IDS = {
    "exchange": "00000002-0000-0ff1-ce00-000000000000",
    "sharepoint": "00000003-0000-0ff1-ce00-000000000000",
    "teams": "cc15fd57-2c6c-4117-a88c-83b1d56b4bbe",
}


def policy(rule: str) -> dict:
    return load(f"policies/{rule}.json")


def minutes(hhmm: str) -> int:
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


def clock(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _out(verdict, why, earliest=None, latest=None, **more):
    out = {"verdict": verdict, "why": why, **more}
    if earliest is not None:
        out |= {"earliest": clock(earliest), "latest": clock(latest)}
    return out


def _unknown(field):
    return _out("unknown", f"The record does not say {field}.", missing=field)


def _covers(incident, pol) -> bool:
    if incident["account"] == "service":  # a program's identity is not a user; user rules never see it
        return False
    users = pol["conditions"]["users"]
    account = EMERGENCY_ACCOUNTS[0] if incident["account"] == "emergency" else incident["account"]
    if account in users.get("excludeUsers", []):
        return False
    return "All" in users["includeUsers"] or account in users["includeUsers"]


def judge(incident: dict, pol: dict) -> dict:
    if minutes(incident["end"]) < minutes(incident["signin"]):
        return _out("unknown", "The times do not fit: the access ends before the sign-in.", missing="end")
    if not _covers(incident, pol):
        return _out("nothing", "The rule does not cover this account.")
    if pol["conditions"].get("userRiskLevels"):
        return _risk(incident, pol)
    if "secureSignInSession" in pol.get("sessionControls", {}):
        return _bind(incident, pol)
    return _strength(incident, pol)


def _strength(incident, pol):
    strength = pol.get("grantControls", {}).get("authenticationStrength", {})
    if strength.get("id") != PHISHING_RESISTANT:
        return _out("nothing", "The rule still accepts a phone prompt, which a false page can pass on.")
    if "method" not in incident:
        return _unknown("how the sign-in was made")
    if incident["by"] != "thief":
        return _out("nothing", "The person's own sign-in on the real page was good; the session came from it.")
    if incident["method"] in PHISHABLE:
        return _out("prevented", "A security key answers only to the real address, so no session is ever made.")
    return _out("nothing", "The sign-in did not depend on a step that a false page can pass on.")


def _bind(incident, pol):
    if "client" not in incident:
        return _unknown("which program used the session")
    kinds = pol["conditions"]["clientAppTypes"]
    if incident["client"] != "desktop" or "mobileAppsAndDesktopClients" not in kinds:
        return _out("nothing", "It ties sessions of desktop and phone programs. This was not one.")
    apps = pol["conditions"]["applications"]["includeApplications"]
    if any(APP_IDS.get(resource) not in apps for _, resource in incident["uses"]):
        return _out("nothing", "Something the thief used is outside the programs the rule covers.")
    if incident["by"] == "owner":
        if "moved" not in incident:
            return _unknown("whether the session left the device")
        if incident["moved"]:
            return _out("prevented", "The session is tied to its device, so the copy does not work elsewhere.")
        return _out("nothing", "The thief worked on the device the session is tied to.")
    if "device" not in incident:
        return _unknown("whether the device is registered")
    if incident["device"] == "unregistered":
        return _out("prevented", "A device that is not registered cannot get a tied session, so it gets none.")
    return _out("nothing", "The thief's device could hold a tied session.")


def _risk(incident, pol):
    if incident["account"] == "guest":
        return _out("nothing", "Microsoft does not offer this remedy for guest accounts.")
    if "risk" not in incident:
        return _unknown("whether a risk was raised")
    if incident["risk"] is None:
        return _out("nothing", "No risk was raised, so the rule had nothing to act on.")
    raised, signin, end = minutes(incident["risk"]), minutes(incident["signin"]), minutes(incident["end"])
    if raised <= signin:
        return _out("prevented", "The risk was known at the sign-in, which is then refused.")
    cuts = {}
    for resource in sorted({resource for _, resource in incident["uses"]}):
        tokens = [minutes(t) for t in incident["tokens"].get(resource, [])]
        renewal = next((t for t in tokens[1:] if t >= raised), None)
        if resource in LISTENS_FOR_USER_RISK:
            cut = (raised, min(raised + PROPAGATION, renewal or end + PROPAGATION))
        elif renewal is not None:
            cut = (renewal, renewal)
        elif tokens:
            cut = tuple(max(raised, tokens[0] + life) for life in TOKEN_LIFE)
        else:
            return _unknown(f"when the {resource} token was issued")
        cuts[resource] = (min(cut[0], end), min(cut[1], end))
    earliest, latest = (max(cut[i] for cut in cuts.values()) for i in (0, 1))
    shown = {resource: [clock(a), clock(b)] for resource, (a, b) in cuts.items()}
    if earliest >= end:
        return _out("nothing", "The risk came too late to change when the access ended.", cuts=shown)
    return _out("cut", "The thief is stopped after the sign-in, not at it.", earliest, latest, cuts=shown)
