"""Puts the findings and the decision together in the words the page shows."""

from datetime import datetime

from . import actor, data, rules

COLUMNS = {
    "StorageBlobLogs": ("TimeGenerated", "AuthenticationType", "RequesterUpn", "CallerIpAddress", "ObjectKey",
                        "StatusCode", "ResponseBodySize", "AuthenticationHash"),
    "SigninLogs": ("TimeGenerated", "UserPrincipalName", "IPAddress", "Location", "ResultType",
                   "AuthenticationRequirement", "UniqueTokenIdentifier"),
    "AzureActivity": ("TimeGenerated", "OperationNameValue", "CallerIpAddress", "ActivityStatusValue", "Properties"),
}


def day(value):
    return f"{value:%B} {value.day}, {value.year}"


def plural(n, word):
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _addresses(rows):
    return sorted({r.get("CallerIpAddress", r.get("IPAddress", "")).split(":")[0] for r in rows})


def _clients(rows):
    index = actor.file_index()
    return len({c for r in rows if r["StatusCode"] == 200 for c in index[r["ObjectKey"]]["clients"]})


def _reads(rows):
    ok = [r for r in rows if r["StatusCode"] == 200]
    return f"{plural(len(ok), 'file read')}, {plural(_clients(rows), 'client')}"


def timeline():
    inv = actor.investigate()
    f = inv["findings"]
    good = [r for r in f["signin"]["rows"] if r["ResultType"] == "0"]
    failed = len(f["signin"]["rows"]) - len(good)
    words = {
        "signin": (
            "Signed in from a new country, second factor not asked",
            (f"{plural(failed, 'wrong password')} first, then in from {good[0]['Location']}. The account usually signs "
            f"in from {inv['person']['UsualCountry']}. The rows also show a renewed session and a second password "
            "sign-in from another address."),
        ),
        "role": ("Gave itself read access to every agency's files",
                 "A role assignment over the whole storage account, by the same account from the same address."),
        "keys": ("Listed the storage account keys",
                 "A storage key opens every file and carries no user name."),
        "oauth": ("Read files with its own sign-in",
                  f"{_reads(f['oauth']['rows'])}. Same account, from the intruder's addresses."),
        "token": ("The same sign-in pass showed up at a second address",
                  (f"{_reads(f['token']['rows'])}, from {', '.join(_addresses(f['token']['rows']))}. "
                  "A sign-in token is the pass the cloud hands out after sign-in: same pass, same actor.")),
        "key": ("Read files with a storage key",
                (f"{_reads(f['key']['rows'])}. No user name in these rows: they are tied to the intruder "
                "by address, after the account listed the keys.")),
        "sas": ("A signed link (a web address that itself opens a file) was used from two addresses",
                f"{_reads(f['sas']['rows'])}. One link, so the new address belongs to the same actor."),
        "unknown": ("Cannot be told from these logs: counted as reached",
                    (f"{_reads(f['unknown']['rows'])}, by key or signed link, from "
                    f"{', '.join(_addresses(f['unknown']['rows']))}. No sign-in, no name, never seen before. "
                    "Nothing shows it was the intruder, and nothing shows it was not.")),
        "backup": ("Nightly backup: not the intruder",
                   (f"{_reads(f['backup']['rows'])}. It uses the storage key too, but from a private address "
                   "that did the same the night before.")),
        "traveler": ("Support agent abroad: not the intruder",
                     f"{_reads(f['traveler']['rows'])}. New country, but the second factor was passed."),
        "own": ("The account's real owner, next morning: not the intruder",
                (f"{_reads(f['own']['rows'])}. Same account, but from its usual address after a second-factor "
                "sign-in.")),
    }
    items = []
    for key, finding in f.items():
        title, detail = words[key]
        items.append({
            "key": key, "tier": finding["tier"], "title": title, "detail": detail,
            "time": finding["rows"][0]["TimeGenerated"], "rows": len(finding["rows"]),
        })
    alarm = inv["alarm"]
    items.append({
        "key": "alarm", "tier": "alarm", "title": "The alarm", "time": alarm["TimeGenerated"], "rows": 0,
        "detail": f"More than {actor.ALARM_READS} files read by one account within {actor.ALARM_MINUTES} minutes.",
    })
    return sorted(items, key=lambda i: (i["tier"] == "not the intruder", i["time"]))


def evidence(key, limit=40):
    finding = actor.investigate()["findings"][key]
    rows = finding["rows"]
    table = "StorageBlobLogs"
    if rows and "OperationNameValue" in rows[0]:
        table = "AzureActivity"
    elif rows and "IPAddress" in rows[0]:
        table = "SigninLogs"
    columns = COLUMNS[table]
    return {
        "sql": finding["sql"], "kql": finding["kql"], "total": len(rows), "columns": columns,
        "rows": [[r[c] for c in columns] for r in rows[:limit]],
    }


def _notes(facts, scope):
    notes = []
    taken = sum(scope["taken_out"].values())
    if facts.encrypted != "none":
        notes.append({"text": "Records encrypted to the HHS standard, with a key that was not taken, are not "
                      "'unsecured'. Azure's own encryption of stored data does not count here: Storage decrypts "
                      "it for anyone allowed to read. This answer means the app encrypted the files before upload.",
                      "link": ("HHS guidance on encryption (Federal Register)",
                               "https://www.govinfo.gov/content/pkg/FR-2009-08-24/html/E9-20169.htm")})
    if facts.reader == "nurse":
        notes.append({"text": "The exception covers an unintentional access by a workforce member, in good "
                      "faith, within their authority, with no further use. It is applied only to Larkspur files read under the account's "
                      "normal sign-in. The logs also show a self-given role and a new country without the second "
                      "factor: write down why you believe good faith.", "link": rules.RULES["breach"]})
    if facts.download == "broke_off":
        notes.append({"text": "You answer that a file cut short cannot be opened. Only reads the log shows as cut "
                      "short are left out, and only where no complete read reached the same client.", "link": None})
    if facts.noticed == "nine_days":
        notes.append({"text": "Noticing late does not restart the clock. The alarm was there on the first morning, "
                      "so the breach counts as discovered that day.", "link": rules.RULES["individuals"]})
    if facts.encrypted != "none" or facts.reader == "nurse" or facts.download == "broke_off":
        left = f"{plural(taken, 'client')} left out by these answers." if taken else "No client drops out."
        notes.append({"text": left, "link": None})
    if not any(scope["reached"].values()):
        pass
    elif facts.open_factors:
        open_ones = len(facts.open_factors)
        verb = "is" if open_ones == 1 else "are"
        which = "All four risk factors are" if open_ones == 4 else f"{open_ones} of the four risk factors {verb}"
        notes.append({"text": f"A breach is presumed. {which} unanswered, and only a person can answer them.",
                      "link": rules.RULES["breach"]})
    elif facts.concluded_low:
        against = sum(getattr(facts, k) == "not_low" for k in rules.FACTORS)
        if against:
            notes.append({"text": f"You recorded a low probability although {against} of 4 answers point against "
                          "it. Write down why.", "link": rules.RULES["breach"]})
    else:
        notes.append({"text": "All four factors are answered. The page does not decide: tick the box if you "
                      "conclude the probability of compromise is low.", "link": rules.RULES["breach"]})
    return notes


def assess(facts):
    dates = rules.assess_dates(facts.noticed)
    found, today = dates["discovered"], dates["today"]
    alarm_at = datetime.strptime(actor.investigate()["alarm"]["TimeGenerated"], "%Y-%m-%dT%H:%M:%SZ")
    scope = rules.scope(actor.reached_reads(), facts)
    base = rules.scope(actor.reached_reads(), rules.Facts())["reached"]
    agencies = []
    for key, info in data.AGENCIES.items():
        counted = {} if facts.concluded_low else scope["reached"].get(key, {})
        if counted:
            clocks = rules.agency_clocks(key, counted, found, today, alarm_at)
        else:
            # The agency's contract speaks of any incident, breach or not.
            clocks = [rules.contract_clock(key, found, today, alarm_at)]
        agencies.append({
            "key": key, "name": info["name"], "contract": info["contract"],
            "clients": len(scope["reached"].get(key, {})), "reached_first": len(base.get(key, {})),
            "clocks": clocks,
        })
    total = sum(a["clients"] for a in agencies)
    hit = sum(1 for a in agencies if a["clients"])
    who = f"{plural(total, 'client')} of {hit} {'agency' if hit == 1 else 'agencies'}"
    if not total:
        level, headline = "none", "No breach of unsecured health information, on these answers"
    elif facts.concluded_low:
        level, headline = "low", f"Not treated as a breach: you recorded a low probability ({who} reached)"
    else:
        level, headline = "breach", f"Treat as a breach: {who}"
    return {
        "level": level, "headline": headline, "total": total, "agency_count": hit,
        "discovered": found, "today": today, "open_factors": len(facts.open_factors), "agencies": agencies, "notes": _notes(facts, scope),
    }
