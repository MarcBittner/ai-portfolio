"""Offboarding: one ordered plan, then a check that nothing of theirs is still live."""
from __future__ import annotations

from . import data

ORDER = ["Okta", "Google Workspace", "AWS IAM user", "AWS role", "GPU compute SSH key", "GitHub", "Datadog",
         "Expert review app"]
CALLS = {
    "Okta": "POST /api/v1/users/{u}/lifecycle/suspend + DELETE /api/v1/users/{u}/sessions",
    "Google Workspace": "users.update suspended=true; transfer Drive to manager",
    "AWS IAM user": "iam delete-access-key + delete-login-profile",
    "AWS role": "iam revoke sessions issued before now",
    "GPU compute SSH key": "remove authorized_keys entry on every node",
    "GitHub": "DELETE /orgs/{org}/members/{u}",
    "Datadog": "POST /api/v2/users/{u}/disable",
    "Expert review app": "deactivate account",
}


def live_credentials(person: str, keys: dict, accounts: dict, direct: list) -> list[str]:
    out = [f"gateway key {k['id']}" for k in keys.values() if k["owner"] == person and k["status"] == "active"]
    out += [f"direct {d['vendor']} key {d['id']}" for d in direct if d["owner"] == person]
    return out + accounts.get(person, [])


def plan(person: str, keys: dict, accounts: dict, direct: list) -> dict:
    steps = [{"system": s, "call": CALLS[s].format(u=person, org="company")}
             for s in ORDER if s in accounts.get(person, [])]
    # Identity first so no new session starts, then keys, which outlive sessions.
    key_steps = [{"system": "Company gateway", "call": f"revoke {k['id']} (project {k['project']})"}
                 for k in keys.values() if k["owner"] == person and k["status"] == "active"]
    key_steps += [{"system": d["vendor"], "call": f"delete {d['id']} in the provider console (bypasses the gateway; used {d['last_used_days']}d ago)"}
                  for d in direct if d["owner"] == person]
    steps[1:1] = key_steps
    steps += [{"system": "MDM", "call": f"lock then wipe {d['device']}"} for d in data.DEVICES if d["owner"] == person]
    return {"person": person, "type": data.PEOPLE[person]["type"], "steps": steps,
            "live_before": live_credentials(person, keys, accounts, direct)}


def execute(person: str, keys: dict, accounts: dict, direct: list) -> dict:
    for k in keys.values():
        if k["owner"] == person:
            k["status"] = "revoked"
    accounts.pop(person, None)
    direct[:] = [d for d in direct if d["owner"] != person]
    return {"person": person, "live_after": live_credentials(person, keys, accounts, direct), "sent": False}
