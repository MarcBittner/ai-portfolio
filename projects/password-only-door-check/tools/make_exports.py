"""Writes the four made-up exports in the shape of Microsoft Graph. Same output on every run."""
import json
import uuid
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src" / "doorcheck" / "data"
TAKEN = date(2027, 1, 4)
EXCHANGE = ("Office 365 Exchange Online", "00000002-0000-0ff1-ce00-000000000000")
SHAREPOINT = ("Office 365 SharePoint Online", "00000003-0000-0ff1-ce00-000000000000")
STOCK = ("Stock system", str(uuid.uuid5(uuid.NAMESPACE_URL, "app/stock")))
CLIENT = {"web": "Browser", "app": "Mobile Apps and Desktop clients", "imap": "IMAP4", "smtp": "Authenticated SMTP"}
SITE_IP, AWAY_IP = "203.0.113.20", "192.0.2.44"

users, registrations, signins = [], [], []
groups = {}


def gid(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "group/" + name))


def group(name, *members):
    groups.setdefault(name, {"id": gid(name), "displayName": name, "members": []})
    for kind, ident in members:
        groups[name]["members"].append({"@odata.type": "#microsoft.graph." + kind, "id": ident})


def use(way="web", where="site", days=8, app=None, devices=1, interactive=True):
    return dict(way=way, where=where, days=days, app=app, devices=devices, interactive=interactive)


def account(key, name, second="push", signs=(), member_of=(), guest=False, admin=False, enabled=True,
            listed=True, last=None):
    """second: push | code | key | blocked (registered, no longer allowed) | none."""
    uid = str(uuid.uuid5(uuid.NAMESPACE_URL, "user/" + key))
    upn = key.replace("_", ".") + ("_partner.example#EXT#@bought.example" if guest else "@bought.example")
    methods = {"push": ["microsoftAuthenticatorPush", "mobilePhone"], "code": ["softwareOneTimePasscode"],
               "key": ["passKeyDeviceBound"], "blocked": ["mobilePhone"], "none": []}[second]
    seen = []
    for n, s in enumerate(signs):
        app = s["app"] or (EXCHANGE if s["way"] in ("imap", "smtp") else SHAREPOINT)
        total = max(s["days"], s["devices"])
        for i in range(total):
            day = TAKEN - timedelta(days=1 + (i * 3 + n) % 29)
            device = f"{key}-device-{i % s['devices'] + 1}"
            seen.append(day)
            signins.append({
                "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"signin/{key}/{n}/{i}")),
                "createdDateTime": f"{day}T{6 + i % 12:02d}:{(i * 7) % 60:02d}:00Z",
                "userId": uid, "userPrincipalName": upn, "userDisplayName": name,
                "appDisplayName": app[0], "appId": app[1],
                "clientAppUsed": CLIENT[s["way"]], "isInteractive": s["interactive"],
                "ipAddress": SITE_IP if s["where"] == "site" else AWAY_IP,
                "conditionalAccessStatus": "notApplied",
                "deviceDetail": {"deviceId": str(uuid.uuid5(uuid.NAMESPACE_URL, "device/" + device)),
                                 "displayName": device},
                "status": {"errorCode": 0},
            })
    for g in member_of:
        group(g, ("user", uid))
    if not listed:
        return uid
    newest = max(seen) if seen else last
    users.append({"id": uid, "displayName": name, "userPrincipalName": upn,
                  "userType": "Guest" if guest else "Member", "accountEnabled": enabled,
                  "createdDateTime": "2024-03-01T08:00:00Z",
                  "signInActivity": {"lastSignInDateTime": f"{newest}T07:00:00Z" if newest else None}})
    registrations.append({"id": uid, "userPrincipalName": upn, "userDisplayName": name,
                          "userType": "guest" if guest else "member", "isAdmin": admin,
                          "isMfaRegistered": second != "none", "isMfaCapable": second not in ("none", "blocked"),
                          "methodsRegistered": methods, "lastUpdatedDateTime": f"{TAKEN}T02:00:00Z"})
    return uid


both = (use("web", "site"), use("web", "away"))
EXC, EXC2, EXC3 = "Second step exceptions", "Exceptions: management", "Exceptions: travelling managers"
EMG, ADM, SRV = "Emergency access accounts", "IT administrators", "Server team"

# The 40 hard accounts. Their answers stand in tests/hard_accounts.csv.
account("ines.varga", "Ines Varga", "push", both, [EXC3, "Office"])                       # h01
account("piet.doorn", "Piet Doorn", "none", [use()], [EXC3, "Office"])                    # h02
account("lena.ost", "Lena Ost", "push", both, ["Office"])                                 # h03
account("warehouse.scanners", "Warehouse B shift scanners", "none",
        [use("app", devices=12, days=24)], ["Warehouse"])                                 # h04
account("labelprinter", "Label printer dock 2", "none", [use("smtp", interactive=False, days=20)])   # h05
account("stockjob", "Nightly stock job", "none",
        [use("app", app=STOCK, interactive=False, days=29)])                              # h06
account("otto.brandt", "Otto Brandt", "none", [], ["Warehouse"], last="2026-08-14")       # h07
account("mira.sol", "Mira Sol", "none", [], ["Warehouse"], last="2026-09-02")             # h08
account("emergency.one", "Emergency account 1", "key", [], [EMG], admin=True)             # h09
account("emergency.two", "Emergency account 2", "none", [], [EMG], admin=True)            # h10
account("r.quist", "Rosa Quist (supplier)", "none", [use("web", "away")], guest=True)     # h11
account("t.amari", "Tariq Amari (supplier)", "push", [use("web", "away")], guest=True)    # h12
account("b.lindqvist", "Bo Lindqvist (supplier)", "none", [use()], guest=True)            # h13
account("sam.kerr", "Sam Kerr", "blocked", [use()], ["Office"], admin=True)               # h14
account("noor.haddad", "Noor Haddad", "none", [use(days=1)], ["Warehouse"])               # h15
account("dario.pinto", "Dario Pinto", "none", [use()], ["Warehouse"])                     # h16
account("kofi.mensah", "Kofi Mensah", "none", [use("app", "away")], ["Field crews"])      # h17
account("ana.ruiz", "Ana Ruiz", "none", both, ["Field crews"])                            # h18
account("temp.picker", "Temp picker", "none", [use()], listed=False)                      # h19
account("chris.moon", "Chris Moon", "push", both, ["Office"])                             # h20
account("chris.moon2", "Chris Moon", "none", [use("app", "away")], ["Field crews"])       # h21
account("vera.holm", "Vera Holm", "push", [use("imap", "away"), use("web", "away")], ["Office"])  # h22
account("yusuf.demir", "Yusuf Demir", "none", [use("imap")], ["Office"])                  # h23
account("gwen.price", "Gwen Price", "push", both, [ADM], admin=True)                      # h24
account("hugo.lamar", "Hugo Lamar", "none", [use()], [ADM], admin=True)                   # h25
account("ida.fors", "Ida Fors", "push", both, ["Finance"])                                # h26
account("jon.abara", "Jon Abara", "none", [use("web", "away")], ["Finance"])              # h27
account("kim.tran", "Kim Tran", "none", [use("web", "away")], ["Finance", EXC])           # h28
account("luis.ferrer", "Luis Ferrer", "push", both, [EXC])                                # h29
account("former.clerk", "Former clerk", "none", [], ["Office"], enabled=False)            # h30
account("nadia.roth", "Nadia Roth", "push", both, ["Buying team"])                        # h31
account("omar.beck", "Omar Beck", "none", [use("web", "away")], ["Buying team"])          # h32
account("pia.sand", "Pia Sand", "push", both, ["Sales"])                                  # h33
account("quentin.oduya", "Quentin Oduya", "none", [use("web", "away")], ["Sales"])        # h34
account("ruth.adler", "Ruth Adler", "code", both, ["Office"])                             # h35
account("stig.nyberg", "Stig Nyberg", "push", [], ["Warehouse"], last="2026-08-30")       # h36
account("tess.arden", "Tess Arden", "none", [], [EXC], last="2026-07-19")                 # h37
account("uma.nair", "Uma Nair", "none", [use()], [SRV], admin=True)                       # h38
account("viktor.hale", "Viktor Hale", "push", [use("app", "away")], ["Field crews"])      # h39
account("wilma.stone", "Wilma Stone", "push", both, [EXC2, "Finance"])                    # h40

# Two more machines and two more old mail programs, then the ordinary staff.
account("copier", "Office copier scan to mail", "none", [use("smtp", interactive=False)])
account("timeclock", "Time clock gateway", "none", [use("app", app=STOCK, interactive=False, days=20)])
account("faxjob", "Old fax forwarder", "none", [use("smtp", interactive=False)], [EXC])
account("erik.vos", "Erik Vos", "push", [use("imap", "site"), use()], ["Office"])
account("fay.moreno", "Fay Moreno", "code", [use("imap", "away")], ["Sales"])

FIRST = ["Alba", "Bram", "Cleo", "Dov", "Edda", "Femi", "Gil", "Hana", "Ilan", "Juno", "Kaja", "Leif", "Mika"]
LAST = ["Ashby", "Brook", "Cadell", "Dunn", "Ekwall", "Falk"]
names = [f"{f} {s}" for s in LAST for f in FIRST]
spare = 120 - len(users)
for i in range(spare):
    name = names[i]
    key = name.lower().replace(" ", ".")
    team = ["Warehouse", "Field crews", "Office", "Sales", "Finance", "Warehouse", "Field crews"][i % 7]
    signs = [use("app", "away")] if team == "Field crews" else both if team in ("Office", "Sales") else [use()]
    second = "none" if i % 9 == 4 else "code" if i % 5 == 0 else "push"
    account(key, name, second, signs, [team])

group(EXC, ("group", gid(EXC2)))
group(EXC2, ("group", gid(EXC3)))
group(ADM, ("group", gid(SRV)))


def policy(name, state, include=None, exclude=(), clients=("all",), controls=("mfa",), **extra):
    who = {"includeUsers": [], "excludeUsers": [], "includeGroups": [], "excludeGroups": [gid(g) for g in exclude]}
    if include is None:
        who["includeUsers"] = ["All"]
    else:
        who["includeGroups"] = [gid(g) for g in include]
    conditions = {"users": who, "applications": {"includeApplications": ["All"], "excludeApplications": [],
                                                  "includeUserActions": []},
                  "clientAppTypes": list(clients)}
    if "outside" in extra:
        conditions["locations"] = {"includeLocations": ["All"], "excludeLocations": ["AllTrusted"]}
    grant = {"operator": "OR", "builtInControls": list(controls)}
    if "strength" in extra:
        grant = {"operator": "OR", "builtInControls": [], "authenticationStrength": {
            "id": "00000000-0000-0000-0000-000000000004", "displayName": "Phishing-resistant MFA"}}
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, "policy/" + name)), "displayName": name, "state": state,
            "conditions": conditions, "grantControls": grant}


policies = [
    policy("Second step for administrators", "enabled", [ADM],
           clients=("browser", "mobileAppsAndDesktopClients")),
    policy("Second step for finance and sales away from sites", "enabled", ["Finance", "Sales"], outside=True),
    policy("Second step for all staff", "enabledForReportingButNotEnforced", exclude=(EMG, EXC)),
    policy("Emergency accounts sign in with a key", "enabled", [EMG], strength=True),
    policy("Managed PCs for the buying team", "enabled", ["Buying team"], controls=("compliantDevice",)),
    policy("Block old mail programs", "disabled", clients=("exchangeActiveSync", "other"), controls=("block",)),
]
locations = [{"@odata.type": "#microsoft.graph.ipNamedLocation",
              "id": str(uuid.uuid5(uuid.NAMESPACE_URL, "location/sites")), "displayName": "Company sites",
              "isTrusted": True,
              "ipRanges": [{"@odata.type": "#microsoft.graph.iPv4CidrRange", "cidrAddress": "203.0.113.0/24"}]}]


def write(name, body):
    (OUT / name).write_text(json.dumps(body, indent=1) + "\n")


write("directory.json", {"taken": str(TAKEN), "users": users, "groups": list(groups.values())})
write("registration.json", {"value": registrations})
write("policies.json", {"value": policies, "namedLocations": locations})
write("signins.json", {"value": sorted(signins, key=lambda s: (s["createdDateTime"], s["id"]))})
print(len(users), "accounts,", len(signins), "sign-ins")
