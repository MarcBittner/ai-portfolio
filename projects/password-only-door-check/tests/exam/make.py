#!/usr/bin/env python3
"""30 made-up companies of 60 accounts, fixed seeds; writes companies.json next to this file."""
import collections
import datetime
import json
import os
import random
import uuid

import sim

HERE = os.path.dirname(os.path.abspath(__file__))
TAKEN = datetime.date(2027, 1, 4)
PR_STRENGTH = {"id": "00000000-0000-0000-0000-000000000004", "displayName": "Phishing-resistant MFA"}
APPS = [
    (sim.EXCHANGE, "Office 365 Exchange Online"),
    ("00000003-0000-0ff1-ce00-000000000000", "Office 365 SharePoint Online"),
    ("cc15fd57-2c6c-4117-a88c-83b1d56b4bbe", "Microsoft Teams"),
    ("aaaaaaaa-1111-4222-8333-000000000001", "Payroll"),
    ("aaaaaaaa-1111-4222-8333-000000000002", "Timesheets"),
]
MODERN_NAMES = ["Browser", "Mobile Apps and Desktop clients"]
OLD_NAMES = ["Exchange ActiveSync", "IMAP4", "POP3", "Authenticated SMTP"]


def company(n):
    rng = random.Random(7000 + n)
    new_id = lambda: str(uuid.UUID(int=rng.getrandbits(128), version=4))
    domain = f"firm{n:02d}.example"
    site_net = f"203.0.{100 + n}"

    kinds = (["normal"] * 34 + ["guest"] * 6 + ["disabled"] * 3 + ["silent"] * 6 +
             ["program"] * 4 + ["shared"] * 3 + ["oldmail"] * 4)
    rng.shuffle(kinds)
    # how well the company has set people up
    reg_weights = [rng.randint(3, 8), rng.randint(1, 5), rng.randint(1, 3), rng.randint(0, 3)]
    users, regs, people = [], [], []
    for i, kind in enumerate(kinds):
        uid = new_id()
        guest = kind == "guest" or (kind == "silent" and rng.random() < 0.2)
        upn = f"{'guest' if guest else 'user'}{i:02d}@{domain}"
        name = f"Account {i:02d}"
        state = rng.choices(["capable", "none", "incapable", "key"], reg_weights)[0]
        if state == "capable":
            methods = rng.choice([["microsoftAuthenticatorPush"], ["mobilePhone"], ["softwareOneTimePasscode", "mobilePhone"]])
        elif state == "key":
            methods = [rng.choice(sorted(sim.KEYS))] + rng.choice([[], ["microsoftAuthenticatorPush"]])
        elif state == "incapable":
            methods = rng.choice([["mobilePhone"], ["softwareOneTimePasscode"]])
        else:
            methods = []
        users.append({"id": uid, "displayName": name, "userPrincipalName": upn,
                      "userType": "Guest" if guest else "Member", "accountEnabled": kind != "disabled",
                      "createdDateTime": "2025-03-01T09:00:00Z", "signInActivity": {"lastSignInDateTime": None}})
        regs.append({"id": uid, "userPrincipalName": upn, "userDisplayName": name,
                     "userType": "guest" if guest else "member", "isAdmin": rng.random() < 0.05,
                     "isMfaRegistered": state != "none", "isMfaCapable": state in ("capable", "key"),
                     "methodsRegistered": methods, "lastUpdatedDateTime": "2027-01-03T00:00:00Z"})
        people.append((uid, upn, name, kind))

    # ---- groups: two levels ----
    groups = []

    def group(name, uids=(), subs=()):
        g = {"id": new_id(), "displayName": name,
             "members": [{"@odata.type": "#microsoft.graph.user", "id": u} for u in uids] +
                        [{"@odata.type": "#microsoft.graph.group", "id": s} for s in subs]}
        groups.append(g)
        return g["id"]

    ids = [p[0] for p in people]
    pick = lambda k: rng.sample(ids, k)
    emergency = group("Emergency access accounts", pick(rng.randint(1, 3)))
    leaves = [group(f"Team {i}", pick(rng.randint(4, 12))) for i in range(6)]
    parents = [group("Department A", pick(3), leaves[0:2]), group("Department B", pick(2), leaves[2:4])]
    guest_ids = [u["id"] for u in users if u["userType"] == "Guest"]
    guests = group("Visitors", guest_ids)
    exempt = group("Exempt devices and programs",
                   [p[0] for p in people if p[3] in ("program", "shared") and rng.random() < 0.5],
                   [leaves[4]] if rng.random() < 0.3 else [])

    # ---- rules ----
    policies = []

    def rule(name, include=None, exclude=(), apps=("All",), not_apps=(), actions=(), clients=("all",),
             outside=False, controls=("mfa",), strength=False, state="enabled"):
        users_c = {"includeUsers": [] if include else ["All"], "excludeUsers": [],
                   "includeGroups": list(include or []), "excludeGroups": [emergency] + list(exclude)}
        cond = {"users": users_c,
                "applications": {"includeApplications": [] if actions else list(apps),
                                 "excludeApplications": list(not_apps), "includeUserActions": list(actions)},
                "clientAppTypes": list(clients)}
        if outside:
            cond["locations"] = {"includeLocations": ["All"], "excludeLocations": ["AllTrusted"]}
        grant = {"operator": "OR", "builtInControls": [] if strength else list(controls)}
        if strength:
            grant["authenticationStrength"] = dict(PR_STRENGTH)
        p = {"id": new_id(), "displayName": name, "state": state, "conditions": cond, "grantControls": grant}
        policies.append(p)
        return p

    rule("Second step for all staff",
         exclude=rng.choice([[], [], [], [exempt], [parents[1]], [leaves[5]]]),
         state="enabledForReportingButNotEnforced")

    some_group = lambda: rng.choice(leaves + parents + parents + [guests])
    some_app = lambda: rng.choice(APPS)[0]
    old = ("exchangeActiveSync", "other")
    reg_action = (sim.REGISTER,)
    menu = [
        lambda: rule("Block old mail", exclude=rng.choice([[], [exempt], [parents[0]]]), clients=old, controls=("block",)),
        lambda: rule("Block old mail for some", include=[some_group()], clients=rng.choice([old, ("other",), ("exchangeActiveSync",)]), controls=("block",)),
        lambda: rule("Modern second step for a team", include=[some_group()], exclude=rng.choice([[], [leaves[1]]]), clients=sim.MODERN),
        lambda: rule("Browser second step", include=[some_group()], clients=("browser",), outside=rng.random() < 0.5),
        lambda: rule("App second step", include=rng.choice([None, [some_group()]]), apps=(some_app(), some_app())),
        lambda: rule("All but one app", include=[some_group()], not_apps=(some_app(),)),
        lambda: rule("Outside second step", include=[some_group()], outside=True),
        lambda: rule("Block outside", include=[some_group()], outside=True, controls=("block",), exclude=rng.choice([[], [leaves[3]]])),
        lambda: rule("Block an app", include=[some_group()], apps=(some_app(),), controls=("block",)),
        lambda: rule("Block a team", include=[rng.choice(leaves)], exclude=[rng.choice(leaves)], controls=("block",)),
        lambda: rule("Keys for some", include=[rng.choice(leaves + parents)], strength=True,
                     apps=rng.choice([("All",), (some_app(),)]), outside=rng.random() < 0.3),
        lambda: rule("Managed device for some", include=[some_group()], controls=("compliantDevice",),
                     apps=rng.choice([("All",), (some_app(),)]), outside=rng.random() < 0.3,
                     clients=rng.choice([("all",), sim.MODERN])),
        lambda: rule("Old report only", controls=("block",), state="enabledForReportingButNotEnforced"),
        lambda: rule("Switched off", controls=("block",), state="disabled"),
    ]
    for make in rng.sample(menu, rng.randint(2, 6)):
        make()
    register_kind = [0, 0, 0, 0, 0, 1, 2, 3, 4, 5][(n * 7) % 10] if n % 10 else rng.randint(1, 5)
    if register_kind == 1:
        rule("Register outside needs second step", actions=reg_action, outside=True)
    elif register_kind == 2:
        rule("Register blocked outside", actions=reg_action, outside=True, controls=("block",))
    elif register_kind == 3:
        rule("Register needs second step for some", include=[some_group()], actions=reg_action)
    elif register_kind == 4:
        rule("Register on managed device", include=rng.choice([None, [some_group()]]), actions=reg_action,
             controls=("compliantDevice",), outside=rng.random() < 0.5)
    elif register_kind == 5:
        rule("Register rule not on", actions=reg_action, outside=True,
             state=rng.choice(["disabled", "enabledForReportingButNotEnforced"]))
    rng.shuffle(policies)

    # ---- sign-ins ----
    signins = []

    def add(uid, upn, name, day, app, client, ip, interactive, device):
        when = TAKEN - datetime.timedelta(days=day)
        signins.append({"id": new_id(),
                        "createdDateTime": f"{when}T{rng.randint(6, 20):02d}:{rng.randint(0, 59):02d}:00Z",
                        "userId": uid, "userPrincipalName": upn, "userDisplayName": name,
                        "appDisplayName": app[1], "appId": app[0], "clientAppUsed": client,
                        "isInteractive": interactive, "ipAddress": ip,
                        "conditionalAccessStatus": "notApplied",
                        "deviceDetail": {"deviceId": device, "displayName": f"PC-{device[:6]}" if device else ""},
                        "status": {"errorCode": 0}})

    def address(where):
        return f"{site_net}.{rng.randint(1, 254)}" if where else f"198.51.100.{rng.randint(1, 254)}"

    def history(uid, upn, name, kind):
        days = rng.sample(range(1, 30), rng.randint(1, 6))
        habit = rng.choice(["site", "home", "mixed"])
        where = lambda: {"site": True, "home": False}.get(habit, rng.random() < 0.5)
        own = [new_id() for _ in range(rng.randint(1, 3))]
        # a few ways, reused across days
        ways = [(rng.choice(APPS), rng.choice(MODERN_NAMES)) for _ in range(rng.randint(1, 3))]
        if kind == "program":
            style = rng.choice(["smtp", "noninteractive", "both"])
            for d in days:
                if style == "smtp" or (style == "both" and rng.random() < 0.5):
                    add(uid, upn, name, d, APPS[0], "Authenticated SMTP", address(where()), style == "smtp", "")
                else:
                    app, client = ways[0]
                    add(uid, upn, name, d, app, client, address(where()), False, "")
        elif kind == "shared":
            devices = [new_id() for _ in range(rng.randint(5, 8))]
            for j, dev in enumerate(devices):
                app, client = rng.choice(ways)
                add(uid, upn, name, days[j % len(days)], app, client, address(where()), True, dev)
        else:
            if kind == "oldmail":
                ways = ways[:1] + [(APPS[0], rng.choice(OLD_NAMES))]
                if rng.random() < 0.3:
                    ways = ways[1:]
            for j, d in enumerate(days):
                app, client = ways[j % len(ways)]
                add(uid, upn, name, d, app, client, address(where()), True, rng.choice(own + [""]))

    for uid, upn, name, kind in people:
        if kind == "silent" or (kind == "disabled" and rng.random() < 0.5):
            continue
        history(uid, upn, name, kind)
    for i in range(rng.randint(0, 3)):
        history(new_id(), f"gone{i}@{domain}", f"Removed {i}", "normal")

    last = {}
    for s in signins:
        last[s["userPrincipalName"]] = max(s["createdDateTime"], last.get(s["userPrincipalName"], ""))
    for u in users:
        u["signInActivity"]["lastSignInDateTime"] = last.get(u["userPrincipalName"])

    locations = [{"@odata.type": "#microsoft.graph.ipNamedLocation", "id": new_id(), "displayName": "Company site",
                  "isTrusted": True, "ipRanges": [{"@odata.type": "#microsoft.graph.iPv4CidrRange",
                                                    "cidrAddress": f"{site_net}.0/24"}]}]
    return {"directory": {"taken": str(TAKEN), "users": users, "groups": groups},
            "registration": {"value": regs},
            "policies": {"value": policies, "namedLocations": locations},
            "signins": {"value": signins}}


def main():
    out, counts = [], collections.Counter()
    for n in range(30):
        exports = company(n)
        ans = sim.answers(exports)
        out.append({"exports": exports, "answers": ans})
        for per in ans.values():
            for choice, (s, u) in per.items():
                counts[choice, "stranger", s] += 1
                counts[choice, "user", u] += 1
    with open(os.path.join(HERE, "companies.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))
    for choice in sim.CHOICES:
        for q in ("stranger", "user"):
            print(choice, q, {a: counts[choice, q, a] for a in ("yes", "no", "unknown")})
    print("accounts", sum(len(c["answers"]) for c in out))
    rules = collections.Counter(p["displayName"] for c in out for p in c["exports"]["policies"]["value"])
    print(dict(rules))


if __name__ == "__main__":
    main()
