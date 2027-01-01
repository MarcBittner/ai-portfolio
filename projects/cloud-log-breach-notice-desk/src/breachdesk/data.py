"""The made-up tenant: two days of logs, the file index and the role list.

Table and column names follow the Azure Monitor tables (a subset of their columns). Every account,
agency, address and client number is made up. Addresses come from the ranges reserved for examples.
"""

import hashlib
import json
import random
from datetime import datetime, timedelta

ACCOUNT = "stclientfiles"
FIRM = "Brindlewick Software"
AGENCIES = {
    "larkspur": {
        "name": "Larkspur Home Support",
        "prefix": "LK",
        "clients": 900,
        "report_within": ("days", 5),
        "contract": "Report any security incident touching our clients within 5 calendar days of discovery.",
    },
    "tamarack": {
        "name": "Tamarack Day Services",
        "prefix": "TM",
        "clients": 300,
        "report_within": ("hours", 72),
        "contract": "Report any security incident touching our clients within 72 hours of discovery.",
    },
    "osprey": {
        "name": "Osprey Family Care",
        "prefix": "OS",
        "clients": 200,
        "report_within": ("days", 15),
        "contract": "Report any security incident touching our clients within 15 calendar days of discovery.",
    },
}

LEAD = "lead.nurse@larkspur.example"
TRAVELER = "support.agent@carecloud.example"
NIGHT_NURSE = "night.nurse@tamarack.example"
EXPORT_JOB = "export.job@osprey.example"

# account, agency, role in words, usual country, usual address
PEOPLE = [
    (LEAD, "larkspur", "Nurse lead. Reads Larkspur files; may also assign roles (too broad)", "US", "198.51.100.24"),
    (TRAVELER, None, "Support agent of the software firm. Reads files for help requests", "US", "198.51.100.10"),
    (NIGHT_NURSE, "tamarack", "Night nurse. Reads Tamarack files", "US", "198.51.100.150"),
    (EXPORT_JOB, "osprey", "Nightly export script under a user account. Reads Osprey files", "US", "198.51.100.80"),
    ("intake@larkspur.example", "larkspur", "Intake clerk. Reads Larkspur files", "US", "198.51.100.24"),
    ("coordinator@tamarack.example", "tamarack", "Care coordinator. Reads Tamarack files", "US", "198.51.100.40"),
    ("billing@osprey.example", "osprey", "Billing clerk. Reads Osprey files", "US", "198.51.100.80"),
]
BACKUP_ADDRESS = "10.20.0.5"

NIGHT1 = datetime(2026, 11, 9)
NIGHT2 = datetime(2026, 11, 10)

ATTACK_ADDRESS = "192.0.2.77"
SECOND_ADDRESS = "192.0.2.140"
THIRD_ADDRESS = "192.0.2.201"


def object_id(account):
    h = hashlib.sha256(account.encode()).hexdigest()
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"


def _hash(kind, seed):
    return f"{kind}({hashlib.sha256(seed.encode()).hexdigest()[:16].upper()})"


def _ts(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


class _Tenant:
    def __init__(self):
        self.rng = random.Random(1110)
        self.signins, self.silent_signins, self.blobs, self.activity = [], [], [], []
        self.files = {}  # ObjectKey -> size
        self.index = []  # (ObjectKey, ClientNumber, Agency, State, SizeBytes)
        self.clients = {}
        for key, a in AGENCIES.items():
            self.clients[key] = [f"{a['prefix']}-{n:04d}" for n in range(1, a["clients"] + 1)]

    def state(self, client):
        prefix, n = client.split("-")
        if prefix == "LK":
            return "WA" if int(n) % 49 == 0 else "OR"
        return "WA" if prefix == "TM" else "OR"

    def file(self, agency, client, kind="care-plan"):
        key = f"/{ACCOUNT}/{agency}/{client}/{kind}.pdf"
        if key not in self.files:
            size = self.rng.randrange(20_000, 900_000)
            self.files[key] = size
            self.index.append((key, client, agency, self.state(client), size))
        return key

    def roster(self, agency, clients):
        key = f"/{ACCOUNT}/{agency}/rosters/roster-2026-11.csv"
        self.files[key] = 48_000
        for c in clients:
            self.index.append((key, c, agency, self.state(c), 48_000))
        return key

    def signin(self, when, who, address, country="US", mfa=True, result="0", table=None):
        (self.signins if table is None else table).append({
            "TimeGenerated": _ts(when),
            "UserPrincipalName": who,
            "UserId": object_id(who),
            "IPAddress": address,
            "Location": country,
            "ResultType": result,
            "AuthenticationRequirement": "multiFactorAuthentication" if mfa else "singleFactorAuthentication",
            "AppDisplayName": "Azure Portal" if who == LEAD else "Client Files",
            "UniqueTokenIdentifier": _hash("uti", f"{who}{when}")[4:-1],
        })

    def read(self, when, key, address, auth, who=None, token="", status=200, cut=False):
        size = self.files[key]
        got = size // self.rng.randrange(3, 9) if cut else size
        self.blobs.append({
            "TimeGenerated": _ts(when),
            "OperationName": "GetBlob",
            "AuthenticationType": auth,
            "RequesterUpn": who if auth == "OAuth" else "",
            "RequesterObjectId": object_id(who) if auth == "OAuth" else "",
            "AuthenticationHash": token,
            "CallerIpAddress": f"{address}:{self.rng.randrange(1024, 65000)}",
            "ObjectKey": key,
            "StatusCode": status,
            "StatusText": "ClientOtherError" if cut else ("Success" if status < 300 else "AuthorizationFailure"),
            "ResponseBodySize": 0 if status >= 300 else got,
        })

    def change(self, when, who, address, operation, detail):
        self.activity.append({
            "TimeGenerated": _ts(when),
            "OperationNameValue": operation,
            "Caller": object_id(who),
            "CallerIpAddress": address,
            "ActivityStatusValue": "Success",
            "Properties": json.dumps(detail),
        })

    def spread(self, start, end, n):
        step = (end - start).total_seconds() / max(n, 1)
        return [start + timedelta(seconds=int(i * step + self.rng.randrange(0, max(int(step), 1)))) for i in range(n)]


def _daytime(t):
    """Ordinary work of both days, which makes up most of the lines."""
    rng = t.rng
    staff = [
        ("intake@larkspur.example", "larkspur", 420),
        ("coordinator@tamarack.example", "tamarack", 200),
        ("billing@osprey.example", "osprey", 120),
        (LEAD, "larkspur", 60),
        (TRAVELER, None, 60),
    ]
    address = {p[0]: p[4] for p in PEOPLE}
    for day in (NIGHT1 - timedelta(days=1), NIGHT1):
        start = day.replace(hour=8)
        for who, agency, n in staff:
            signed = start + timedelta(minutes=rng.randrange(0, 40))
            t.signin(signed, who, address[who])
            token = _hash("sha256", f"{who}{day}")
            for when in t.spread(signed + timedelta(minutes=5), day.replace(hour=17, minute=45), n):
                a = agency or rng.choice(list(AGENCIES))
                denied = rng.random() < 0.01
                other = rng.choice([k for k in AGENCIES if k != a])
                key = t.file(other if denied else a, rng.choice(t.clients[other if denied else a]))
                t.read(when, key, address[who], "OAuth", who, token, status=403 if denied else 200)
        for when in t.spread(day.replace(hour=18), day.replace(hour=23, minute=30), 40):
            a = rng.choice(list(AGENCIES))
            link = f"family-{rng.randrange(10**9)}"
            t.read(when, t.file(a, rng.choice(t.clients[a]), "monthly-summary"),
                   f"203.0.113.{rng.randrange(2, 55)}", "SAS", token=_hash("sas-signature", link))


def _night_work(t):
    """The same ordinary work on both nights: backup, night shift, export script, family links."""
    rng = t.rng
    key_hash = _hash("key1", "account-key")
    for n, night in enumerate((NIGHT1, NIGHT2)):
        for when in t.spread(night.replace(hour=2), night.replace(hour=4, minute=30), 320):
            a = rng.choice(list(AGENCIES))
            t.read(when, t.file(a, rng.choice(t.clients[a])), BACKUP_ADDRESS, "AccountKey", token=key_hash)
        t.signin(night.replace(hour=0, minute=50), NIGHT_NURSE, "198.51.100.150")
        for when in t.spread(night.replace(hour=1), night.replace(hour=4, minute=50), 36):
            t.read(when, t.file("tamarack", rng.choice(t.clients["tamarack"]), "medication-list"),
                   "198.51.100.150", "OAuth", NIGHT_NURSE, _hash("sha256", f"nurse{n}"))
        t.signin(night.replace(hour=3, minute=14), EXPORT_JOB, "198.51.100.80", mfa=False)
        for when in t.spread(night.replace(hour=3, minute=15), night.replace(hour=3, minute=40), 45):
            t.read(when, t.file("osprey", rng.choice(t.clients["osprey"]), "visit-log"),
                   "198.51.100.80", "OAuth", EXPORT_JOB, _hash("sha256", f"export{n}"))
        # A family opens the same signed link again: its signature was seen in the evening.
        evening = [r for r in t.blobs if r["AuthenticationType"] == "SAS" and r["TimeGenerated"] < _ts(night)]
        for i, when in enumerate(t.spread(night.replace(hour=0, minute=20), night.replace(hour=5), 6)):
            old = evening[-1 - i]
            t.read(when, old["ObjectKey"], old["CallerIpAddress"].split(":")[0], "SAS",
                   token=old["AuthenticationHash"])
    # The support agent works from abroad on the second night, with the second factor.
    t.signin(NIGHT2.replace(hour=2, minute=18), TRAVELER, "203.0.113.130", country="PT")
    for when in t.spread(NIGHT2.replace(hour=2, minute=20), NIGHT2.replace(hour=3, minute=20), 14):
        a = rng.choice(list(AGENCIES))
        t.read(when, t.file(a, rng.choice(t.clients[a])), "203.0.113.130", "OAuth", TRAVELER,
               _hash("sha256", "travel"))
    # The real nurse lead reads from the office after waking up. Same account, not the intruder.
    t.signin(NIGHT2.replace(hour=5, minute=35), LEAD, "198.51.100.24")
    for when in t.spread(NIGHT2.replace(hour=5, minute=40), NIGHT2.replace(hour=5, minute=55), 5):
        t.read(when, t.file("larkspur", rng.choice(t.clients["larkspur"])), "198.51.100.24", "OAuth", LEAD,
               _hash("sha256", "lead-morning"))


def _attack(t):
    rng = t.rng
    at = lambda h, m, s=0: NIGHT2.replace(hour=h, minute=m, second=s)

    def pool(agency):
        shuffled = list(t.clients[agency])
        rng.shuffle(shuffled)
        return shuffled

    lk, tm, os_ = pool("larkspur"), pool("tamarack"), pool("osprey")

    def take(source, n):
        taken = source[:n]
        del source[:n]
        return taken

    lk_token, lk_key, lk_cut, lk_unknown = take(lk, 300), take(lk, 150), take(lk, 60), take(lk, 28)
    tm_token, tm_key, tm_unknown = take(tm, 40), take(tm, 9), take(tm, 2)
    os_key, os_sas, os_unknown = take(os_, 14), take(os_, 7), take(os_, 2)

    for s in (2, 31):
        t.signin(at(1, 36, s), LEAD, ATTACK_ADDRESS, country="NL", mfa=False, result="50126")
    t.signin(at(1, 38, 12), LEAD, ATTACK_ADDRESS, country="NL", mfa=False)
    t.change(at(1, 46, 3), LEAD, ATTACK_ADDRESS, "Microsoft.Authorization/roleAssignments/write",
             {"role": "Storage Blob Data Reader", "scope": ACCOUNT, "principal": LEAD})
    t.change(at(1, 51, 40), LEAD, ATTACK_ADDRESS, "Microsoft.Storage/storageAccounts/listKeys/action",
             {"account": ACCOUNT})

    def oauth(clients, start, end, token, address):
        keys = [t.file("larkspur" if c.startswith("LK") else "tamarack", c) for c in clients]
        for when, key in zip(t.spread(start, end, len(keys)), keys):
            t.read(when, key, address, "OAuth", LEAD, token)

    first = _hash("sha256", "attack-token-1")
    roster = t.roster("larkspur", lk_token[:40])
    oauth(lk_token[:200], at(1, 58), at(2, 30), first, ATTACK_ADDRESS)
    t.read(at(2, 30, 30), roster, ATTACK_ADDRESS, "OAuth", LEAD, first)
    # The same token shows up from a second address.
    oauth(tm_token[:25], at(2, 31), at(2, 52), first, SECOND_ADDRESS)
    oauth(lk_token[200:230], at(2, 31), at(2, 52), first, ATTACK_ADDRESS)
    t.signin(at(2, 52, 40), LEAD, ATTACK_ADDRESS, country="NL", mfa=False, table=t.silent_signins)
    oauth(lk_token[230:270] + tm_token[25:], at(2, 55), at(3, 25), _hash("sha256", "attack-token-2"),
          ATTACK_ADDRESS)
    t.signin(at(3, 28, 5), LEAD, THIRD_ADDRESS, country="NL", mfa=False)
    oauth(lk_token[270:], at(3, 30), at(3, 44), _hash("sha256", "attack-token-3"), THIRD_ADDRESS)

    key_hash = _hash("key1", "account-key")

    def by_key(clients, agency, start, end, address, cut=False, kind="care-plan"):
        for when, c in zip(t.spread(start, end, len(clients)), clients):
            t.read(when, t.file(agency, c, kind), address, "AccountKey", token=key_hash, cut=cut)

    by_key(lk_key[:50], "larkspur", at(2, 5), at(2, 28), ATTACK_ADDRESS)
    by_key(lk_key[50:], "larkspur", at(2, 40), at(3, 35), ATTACK_ADDRESS)
    by_key(tm_key, "tamarack", at(2, 45), at(3, 10), ATTACK_ADDRESS)
    by_key(os_key, "osprey", at(3, 10), at(3, 30), ATTACK_ADDRESS)

    link = _hash("sas-signature", "attack-link")
    for i, (when, c) in enumerate(zip(t.spread(at(3, 45), at(3, 58), len(os_sas)), os_sas)):
        # The link is first opened where the intruder already is, then somewhere else.
        address = ATTACK_ADDRESS if i < 2 else "203.0.113.9"
        t.read(when, t.file("osprey", c), address, "SAS", token=link)

    by_key(lk_cut, "larkspur", at(3, 50), at(4, 6), ATTACK_ADDRESS, cut=True, kind="assessment")

    # Nothing ties these two addresses to anyone.
    by_key(lk_unknown, "larkspur", at(3, 55), at(4, 20), "203.0.113.200")
    by_key(tm_unknown, "tamarack", at(4, 0), at(4, 10), "203.0.113.200")
    other_link = _hash("sas-signature", "unknown-link")
    for when, c in zip(t.spread(at(4, 12), at(4, 25), len(os_unknown)), os_unknown):
        t.read(when, t.file("osprey", c), "203.0.113.61", "SAS", token=other_link)


def build():
    """Every table as a list of rows. Same result on every call."""
    t = _Tenant()
    _daytime(t)
    _night_work(t)
    _attack(t)
    by_time = lambda rows: sorted(rows, key=lambda r: r["TimeGenerated"])
    return {
        "SigninLogs": by_time(t.signins),
        "AADNonInteractiveUserSignInLogs": by_time(t.silent_signins),
        "StorageBlobLogs": by_time(t.blobs),
        "AzureActivity": by_time(t.activity),
        "FileIndex": [
            dict(zip(("ObjectKey", "ClientNumber", "Agency", "State", "SizeBytes"), row)) for row in t.index
        ],
        "RoleList": [
            {"Account": a, "ObjectId": object_id(a), "Agency": g or "", "Role": r, "UsualCountry": c,
             "UsualAddress": ip}
            for a, g, r, c, ip in PEOPLE
        ],
    }
