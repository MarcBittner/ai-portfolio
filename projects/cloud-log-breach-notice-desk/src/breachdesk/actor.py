"""Who is the same actor. Each finding is one SQL query; the page shows the text that ran.

The joins: the account and its address (sign-ins, role changes, reads), the sign-in token (the same
AuthenticationHash from another address) and the signed link (the same signature). A storage key names
nobody and is the same for everyone who holds it, so a key read is tied to someone by address only.
No column ties a sign-in record to a storage read, so that join is account, address and time.

Every value placed in a query comes from the made-up tables, never from a visitor.
"""

from functools import lru_cache

from . import data, db

ALARM_READS = 80
ALARM_MINUTES = 15
NIGHT_END = "2026-11-10T06:00:00Z"
ADDR = "substr(CallerIpAddress, 1, instr(CallerIpAddress, ':') - 1)"

SIGNIN_COLUMNS = (
    "TimeGenerated, UserPrincipalName, IPAddress, Location, ResultType, AuthenticationRequirement, "
    "UniqueTokenIdentifier"
)


def _in(values):
    return "(" + ", ".join(f"'{v}'" for v in sorted(values)) + ")"


ALARM_SQL = f"""SELECT TimeGenerated, RequesterUpn, reads FROM (
  SELECT TimeGenerated, RequesterUpn,
         COUNT(*) OVER (PARTITION BY RequesterUpn
                        ORDER BY CAST(strftime('%s', TimeGenerated) AS INTEGER)
                        RANGE BETWEEN {ALARM_MINUTES * 60} PRECEDING AND CURRENT ROW) AS reads
  FROM StorageBlobLogs WHERE AuthenticationType = 'OAuth' AND StatusCode = 200)
WHERE reads > {ALARM_READS} ORDER BY TimeGenerated LIMIT 1"""
ALARM_KQL = (
    'StorageBlobLogs\n| where AuthenticationType == "OAuth" and StatusCode == 200\n'
    f"| summarize reads = count() by RequesterUpn, bin(TimeGenerated, {ALARM_MINUTES}m)\n"
    f"| where reads > {ALARM_READS}\n// fixed windows here; the query that ran uses a sliding one"
)


def _alarm():
    return db.query(ALARM_SQL)[0]


@lru_cache(maxsize=1)
def investigate():
    alarm = _alarm()
    account = alarm["RequesterUpn"]
    person = db.query(f"SELECT * FROM RoleList WHERE Account = '{account}'")[0]
    oid, usual = person["ObjectId"], person["UsualCountry"]
    findings = {}

    def finding(key, tier, sql, kql):
        findings[key] = {"key": key, "tier": tier, "sql": sql, "kql": kql, "rows": db.query(sql)}
        return findings[key]["rows"]

    unusual = (
        f"UserPrincipalName = '{account}' AND Location <> '{usual}'\n"
        "  AND AuthenticationRequirement = 'singleFactorAuthentication'"
    )
    signins = finding(
        "signin", "intruder",
        f"SELECT {SIGNIN_COLUMNS} FROM SigninLogs\nWHERE {unusual}\nUNION ALL\n"
        f"SELECT {SIGNIN_COLUMNS} FROM AADNonInteractiveUserSignInLogs\nWHERE {unusual}\nORDER BY TimeGenerated",
        f'union SigninLogs, AADNonInteractiveUserSignInLogs\n| where UserPrincipalName == "{account}"\n'
        f'| where Location != "{usual}" and AuthenticationRequirement == "singleFactorAuthentication"\n'
        "| order by TimeGenerated asc",
    )
    good = [r for r in signins if r["ResultType"] == "0"]
    start = good[0]["TimeGenerated"]
    addresses = {r["IPAddress"] for r in good}

    def activity(key, operation):
        return finding(
            key, "intruder",
            "SELECT * FROM AzureActivity\n"
            f"WHERE Caller = '{oid}' AND CallerIpAddress IN {_in(addresses)}\n"
            f"  AND TimeGenerated >= '{start}' AND OperationNameValue LIKE '%{operation}'",
            f'AzureActivity\n| where Caller == "{oid}" and CallerIpAddress in {_in(addresses)}\n'
            f'| where TimeGenerated >= datetime({start}) and OperationNameValue endswith "{operation}"',
        )

    activity("role", "roleAssignments/write")
    listed = activity("keys", "listKeys/action")[0]["TimeGenerated"]

    own = (
        f"AuthenticationType = 'OAuth' AND RequesterObjectId = '{oid}'\n"
        f"  AND {ADDR} IN {_in(addresses)} AND TimeGenerated >= '{start}'"
    )
    kql_addr = '| extend Address = tostring(split(CallerIpAddress, ":")[0])'
    finding(
        "oauth", "intruder",
        f"SELECT * FROM StorageBlobLogs\nWHERE {own}\nORDER BY TimeGenerated",
        f'StorageBlobLogs\n{kql_addr}\n| where AuthenticationType == "OAuth" and RequesterObjectId == "{oid}"\n'
        f"| where Address in {_in(addresses)} and TimeGenerated >= datetime({start})",
    )
    moved = finding(
        "token", "intruder",
        "SELECT * FROM StorageBlobLogs\nWHERE AuthenticationType = 'OAuth' AND AuthenticationHash IN (\n"
        f"    SELECT AuthenticationHash FROM StorageBlobLogs WHERE {own})\n"
        f"  AND {ADDR} NOT IN {_in(addresses)}\nORDER BY TimeGenerated",
        f"let tokens = StorageBlobLogs\n{kql_addr}\n| where RequesterObjectId == \"{oid}\" and Address in "
        f"{_in(addresses)}\n| distinct AuthenticationHash;\nStorageBlobLogs\n{kql_addr}\n"
        f"| where AuthenticationHash in (tokens) and Address !in {_in(addresses)}",
    )
    addresses |= {r["CallerIpAddress"].split(":")[0] for r in moved}

    finding(
        "key", "intruder",
        "SELECT * FROM StorageBlobLogs\nWHERE AuthenticationType = 'AccountKey'\n"
        f"  AND {ADDR} IN {_in(addresses)} AND TimeGenerated >= '{listed}'\nORDER BY TimeGenerated",
        f'StorageBlobLogs\n{kql_addr}\n| where AuthenticationType == "AccountKey" and Address in {_in(addresses)}\n'
        f"| where TimeGenerated >= datetime({listed})",
    )
    linked = finding(
        "sas", "intruder",
        "SELECT * FROM StorageBlobLogs\nWHERE AuthenticationType = 'SAS' AND AuthenticationHash IN (\n"
        "    SELECT AuthenticationHash FROM StorageBlobLogs\n"
        f"    WHERE AuthenticationType = 'SAS' AND {ADDR} IN {_in(addresses)})\nORDER BY TimeGenerated",
        f"let links = StorageBlobLogs\n{kql_addr}\n| where AuthenticationType == \"SAS\" and Address in "
        f"{_in(addresses)}\n| distinct AuthenticationHash;\nStorageBlobLogs\n"
        '| where AuthenticationType == "SAS" and AuthenticationHash in (links)',
    )
    addresses |= {r["CallerIpAddress"].split(":")[0] for r in linked}

    backup = (
        f"AuthenticationType = 'AccountKey' AND {ADDR} LIKE '10.%'\n  AND {ADDR} IN (\n"
        f"    SELECT {ADDR} FROM StorageBlobLogs\n"
        f"    WHERE AuthenticationType = 'AccountKey' AND TimeGenerated < '{start}')"
    )
    finding(
        "unknown", "cannot be told",
        "SELECT * FROM StorageBlobLogs\nWHERE AuthenticationType IN ('AccountKey', 'SAS')\n"
        f"  AND TimeGenerated >= '{listed}' AND TimeGenerated < '{NIGHT_END}'\n"
        f"  AND {ADDR} NOT IN {_in(addresses)}\n"
        f"  AND {ADDR} NOT IN (SELECT IPAddress FROM SigninLogs\n"
        "      WHERE AuthenticationRequirement = 'multiFactorAuthentication')\n"
        f"  AND NOT ({backup})\n"
        "  AND NOT (AuthenticationType = 'SAS' AND AuthenticationHash IN (\n"
        f"      SELECT AuthenticationHash FROM StorageBlobLogs WHERE TimeGenerated < '{listed}'))\n"
        "ORDER BY TimeGenerated",
        "let earlier = StorageBlobLogs | where TimeGenerated < datetime(" + listed + ") "
        "| distinct AuthenticationHash;\nlet staff = SigninLogs | where AuthenticationRequirement == "
        f'"multiFactorAuthentication" | distinct IPAddress;\nStorageBlobLogs\n{kql_addr}\n'
        f'| where AuthenticationType in ("AccountKey", "SAS") and TimeGenerated >= datetime({listed})\n'
        f"| where Address !in {_in(addresses)} and Address !in (staff) and not(ipv4_is_private(Address))\n"
        '| where not(AuthenticationType == "SAS" and AuthenticationHash in (earlier))',
    )

    night = f"TimeGenerated >= '{start}' AND TimeGenerated < '{NIGHT_END}'"
    finding(
        "backup", "not the intruder",
        f"SELECT * FROM StorageBlobLogs\nWHERE {backup}\n  AND {night}\nORDER BY TimeGenerated",
        f'StorageBlobLogs\n{kql_addr}\n| where AuthenticationType == "AccountKey" and ipv4_is_private(Address)\n'
        f"| where TimeGenerated >= datetime({start})",
    )
    finding(
        "traveler", "not the intruder",
        "SELECT b.* FROM StorageBlobLogs b\nWHERE b.AuthenticationType = 'OAuth' AND b.RequesterUpn IN (\n"
        "    SELECT UserPrincipalName FROM SigninLogs s JOIN RoleList r ON r.Account = s.UserPrincipalName\n"
        "    WHERE s.Location <> r.UsualCountry AND s.AuthenticationRequirement = 'multiFactorAuthentication')\n"
        f"  AND b.{night.replace(' AND ', ' AND b.')}\nORDER BY b.TimeGenerated",
        'let abroad = SigninLogs\n| where Location != "US" and AuthenticationRequirement == '
        '"multiFactorAuthentication"\n| distinct UserPrincipalName;\nStorageBlobLogs\n'
        f"| where RequesterUpn in (abroad) and TimeGenerated >= datetime({start})",
    )
    finding(
        "own", "not the intruder",
        "SELECT * FROM StorageBlobLogs\n"
        f"WHERE RequesterObjectId = '{oid}' AND {ADDR} = '{person['UsualAddress']}'\n  AND {night}\n"
        "ORDER BY TimeGenerated",
        f'StorageBlobLogs\n{kql_addr}\n| where RequesterObjectId == "{oid}" and Address == '
        f'"{person["UsualAddress"]}"\n| where TimeGenerated >= datetime({start})',
    )
    return {"alarm": alarm, "account": account, "person": person, "start": start, "listed": listed,
            "addresses": addresses, "findings": findings}


@lru_cache(maxsize=1)
def file_index():
    index = {}
    for r in db.query("SELECT * FROM FileIndex"):
        entry = index.setdefault(r["ObjectKey"], {"agency": r["Agency"], "size": r["SizeBytes"], "clients": {}})
        entry["clients"][r["ClientNumber"]] = r["State"]
    return index


def reached_reads():
    """Successful reads by the intruder, and by someone the logs cannot name."""
    index = file_index()
    out = []
    for key in ("oauth", "token", "key", "sas", "unknown"):
        for row in investigate()["findings"][key]["rows"]:
            if row["StatusCode"] != 200:
                continue
            entry = index[row["ObjectKey"]]
            out.append({
                "finding": key, "row": row, "agency": entry["agency"], "auth": row["AuthenticationType"],
                "by_account": key in ("oauth", "token"), "cut": row["ResponseBodySize"] < entry["size"],
                "clients": entry["clients"], "address": row["CallerIpAddress"].split(":")[0],
            })
    return sorted(out, key=lambda r: r["row"]["TimeGenerated"])


def names():
    return {k: v["name"] for k, v in data.AGENCIES.items()}
