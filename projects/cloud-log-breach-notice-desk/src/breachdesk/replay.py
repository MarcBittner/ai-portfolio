"""The same night again with containment steps in force. A model of what each step does, with its
assumptions written beside it; nothing is changed anywhere."""

from collections import Counter
from datetime import datetime, timedelta

from . import actor, db

RESPONSE_MINUTES = 20
TOKEN_MINUTES = 75
ROLE_MINUTES = 10

STEPS = {
    "end_sessions": (
        "End the account's sessions",
        f"No new token for the session. A token already issued works until it expires (assumed {TOKEN_MINUTES} min).",
        "https://learn.microsoft.com/en-us/entra/identity/users/users-revoke-access",
    ),
    "remove_role": (
        "Remove the role it gave itself",
        f"It keeps reading its own agency's files. Takes up to {ROLE_MINUTES} minutes to act.",
        "https://learn.microsoft.com/en-us/azure/role-based-access-control/troubleshooting",
    ),
    "block_public": (
        "Block the public path to storage",
        "Only addresses inside the private network get through, for everyone.",
        "",
    ),
    "require_mfa": (
        "Require the second factor",
        "Stops new password sign-ins without it. Assumed not to end a session that already exists.",
        "",
    ),
    "rotate_keys": (
        "Replace the storage keys",
        "Ends both keys and every link signed with them.",
        "https://learn.microsoft.com/en-us/azure/storage/common/storage-account-keys-manage",
    ),
}

WHO = {
    "198.51.100.150": "Night nurse at Tamarack, from home",
    "198.51.100.80": "Osprey's nightly export script",
    "198.51.100.24": "The nurse lead, reading from the office",
    "203.0.113.130": "Support agent, working abroad",
    actor.data.BACKUP_ADDRESS: "Nightly backup",
}


def _parse(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


def effect_time():
    return _parse(actor.investigate()["alarm"]["TimeGenerated"]) + timedelta(minutes=RESPONSE_MINUTES)


def _signins():
    rows = []
    for table, silent in (("SigninLogs", False), ("AADNonInteractiveUserSignInLogs", True)):
        for r in db.query(f"SELECT * FROM {table} WHERE ResultType = '0'"):
            rows.append((_parse(r["TimeGenerated"]), r["UserPrincipalName"], r["AuthenticationRequirement"], silent))
    return sorted(rows)


def _issued(reads):
    """For each token: the sign-in that issued it, the last one of that account before its first use."""
    signins, out = _signins(), {}
    for row in reads:
        token = row["AuthenticationHash"]
        if row["AuthenticationType"] != "OAuth" or token in out:
            continue
        first = _parse(row["TimeGenerated"])
        out[token] = max((s for s in signins if s[1] == row["RequesterUpn"] and s[0] <= first), default=None)
    return out


def blocking_step(row, agency, steps, at, issued):
    """The first chosen step that would have refused this read, or None."""
    when = _parse(row["TimeGenerated"])
    auth = row["AuthenticationType"]
    address = row["CallerIpAddress"].split(":")[0]
    oauth = auth == "OAuth"
    token = issued.get(row["AuthenticationHash"]) if oauth else None
    account = actor.investigate()["account"]
    if "block_public" in steps and not address.startswith("10."):
        return "block_public"
    if "rotate_keys" in steps and auth in ("AccountKey", "SAS"):
        return "rotate_keys"
    if "remove_role" in steps and oauth and row["RequesterUpn"] == account and agency != "larkspur" \
            and when >= at + timedelta(minutes=ROLE_MINUTES):
        return "remove_role"
    if token:
        signed, who, requirement, silent = token
        expired = when >= signed + timedelta(minutes=TOKEN_MINUTES)
        if "end_sessions" in steps and who == account and ((silent and signed >= at) or expired):
            return "end_sessions"
        if "require_mfa" in steps and not silent and signed >= at \
                and requirement == "singleFactorAuthentication":
            return "require_mfa"
    return None


def replay(steps):
    at = effect_time()
    reads = actor.reached_reads()
    legit = db.query(
        "SELECT * FROM StorageBlobLogs WHERE StatusCode = 200 AND TimeGenerated >= '2026-11-10T00:00:00Z' "
        f"AND TimeGenerated >= '{at:%Y-%m-%dT%H:%M:%SZ}' AND TimeGenerated < '{actor.NIGHT_END}' "
        "ORDER BY TimeGenerated"
    )
    bad = {id_of(r["row"]) for r in reads}
    legit = [r for r in legit if id_of(r) not in bad]
    issued = _issued([r["row"] for r in reads] + legit)
    index = actor.file_index()

    before, stopped, through = [], [], []
    for r in reads:
        if _parse(r["row"]["TimeGenerated"]) < at:
            before.append(r)
            continue
        step = blocking_step(r["row"], r["agency"], steps, at, issued)
        (stopped if step else through).append({**r, "step": step})

    def clients(items):
        return {c for r in items for c in r["clients"]}

    paths = {}
    for r in through:
        label = {"OAuth": "with a sign-in token", "AccountKey": "with a storage key", "SAS": "with a signed link"}
        paths.setdefault(label[r["auth"]], []).append(r)

    hurt = []
    for r in legit:
        step = blocking_step(r, index[r["ObjectKey"]]["agency"], steps, at, issued)
        if step:
            address = r["CallerIpAddress"].split(":")[0]
            hurt.append((WHO.get(address, "Families opening a signed link"), step, r))
    groups = Counter((who, step) for who, step, _ in hurt)
    return {
        "effect_time": f"{at:%Y-%m-%dT%H:%M:%SZ}",
        "total": len(reads),
        "already": len(before),
        "stopped": len(stopped),
        "through": len(through),
        "clients_spared": len(clients(stopped) - clients(before) - clients(through)),
        "paths": [
            {"path": p, "reads": len(items), "last": items[-1]["row"]["TimeGenerated"]}
            for p, items in paths.items()
        ],
        "through_rows": [r["row"] for r in through][:50],
        "by_step": dict(Counter(r["step"] for r in stopped)),
        "legit_stopped": len(hurt),
        "legit": [
            {"who": who, "step": STEPS[step][0], "reads": n,
             "rows": [r for w, s, r in hurt if (w, s) == (who, step)][:5]}
            for (who, step), n in groups.items()
        ],
    }


def id_of(row):
    return row["TimeGenerated"], row["CallerIpAddress"], row["ObjectKey"]
