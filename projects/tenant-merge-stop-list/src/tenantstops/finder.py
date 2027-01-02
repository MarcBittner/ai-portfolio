"""Reads the exports of several Azure accounts and says what stops when one of them changes directory."""

import ipaddress
from datetime import date, datetime, timedelta

from tenantstops.rules import KNOWN_KINDS, PLUMBING, ROLES

TODAY = datetime(2027, 1, 11, 8, 0)
RANK = {"campers": 0, "money": 1, "staff": 2}


def _time(text: str) -> datetime:
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


def _say(day: date) -> str:
    return f"{day:%A}, {day:%B} {day.day}"


class Index:
    def __init__(self, ex: dict):
        self.ex = ex
        self.accounts = {a["key"]: a for a in ex["accounts"]}
        self.main = next(a["key"] for a in ex["accounts"] if a["main"])
        self.by_sub = {a["subscriptionId"].lower(): a["key"] for a in ex["accounts"]}
        self.by_tenant = {a["tenantId"].lower(): a["key"] for a in ex["accounts"]}
        self.resources = {r["id"].lower(): r for r in ex["resources"]}
        self.principals = {p["id"].lower(): p for p in ex["servicePrincipals"]}
        self.apps = {a["appId"].lower(): a for a in ex["applications"]}
        self.groups = {g["id"].lower(): g for g in ex["groups"]}
        self.users = {u["id"].lower(): u for u in ex["users"]}
        self.repos = {r["full_name"].lower(): r for r in ex["github"]}
        self.mi_home = {r["identity"]["principalId"].lower(): r for r in ex["resources"] if r.get("identity")}
        self.by_ip = {r["properties"]["outboundIpAddresses"]: r for r in ex["resources"]
                      if r["properties"].get("outboundIpAddresses")}
        self.signins: dict[str, list[dict]] = {}
        for s in ex["signIns"]:
            who = (s.get("servicePrincipalId") or s.get("userId") or "").lower()
            if TODAY - timedelta(days=30) <= _time(s["createdDateTime"]) <= TODAY:
                self.signins.setdefault(who, []).append(s)

    def account_of(self, resource: dict) -> str:
        return self.by_sub[resource["subscriptionId"].lower()]

    def under(self, scope: str, role: str) -> list[dict]:
        scope = scope.lower().rstrip("/")
        kinds = ROLES.get(role, (None, ""))[0]
        return [r for rid, r in self.resources.items()
                if (rid == scope or rid.startswith(scope + "/")) and r["type"] not in PLUMBING
                and (kinds is None or r["type"] in kinds)]

    def members(self, group: str, seen: set | None = None) -> set[str]:
        seen = seen if seen is not None else set()
        out = set()
        for m in self.groups[group]["members"]:
            m = m.lower()
            if m in self.groups and m not in seen:
                seen.add(m)
                out |= self.members(m, seen)
            elif m in self.users:
                out.add(m)
        return out


def _habit(rows: list[dict]) -> tuple[str, int]:
    """How often a program signs in, read from its own rows; the number is a weekday or a day of the month."""
    times = sorted(_time(r["createdDateTime"]) for r in rows)
    days = {t.date() for t in times}
    if len(times) > len(days) and len(days) > 10:
        return "constant", 0
    if len(days) > 15:
        return "nightly", 0
    if len(days) >= 3:
        weekdays = [t.weekday() for t in times]
        return "release", max(set(weekdays), key=weekdays.count)
    return "monthly", times[-1].day


def _notice(habit: tuple[str, int], managed: bool, saturday: date) -> tuple[str, str]:
    kind, number = habit
    sunday, monday = saturday + timedelta(1), saturday + timedelta(2)
    if kind == "constant":
        if managed:
            # Azure may go on accepting the old pass for a while, so no single hour is claimed.
            return saturday.isoformat(), "between Saturday night and Sunday night (the old pass may last a day)"
        return saturday.isoformat(), "on Saturday night"
    if kind == "nightly":
        if managed:
            return monday.isoformat(), "by Monday morning (the old pass may last a day)"
        return sunday.isoformat(), f"on {_say(sunday)}, after the night's run"
    if kind == "release":
        day = saturday + timedelta((number - saturday.weekday()) % 7 or 7)
        return day.isoformat(), f"at the next release, likely {_say(day)}"
    year, month = saturday.year, saturday.month
    if number <= saturday.day:
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    day = date(year, month, min(number, 28))
    return day.isoformat(), f"only on {_say(day)}"


def _place(ix: Index, rows: list[dict], targets: dict) -> dict:
    """A program no service in any list sends from: look for the same visit in the network log."""
    gateways = [r for r in ix.resources.values() if r["type"] == "microsoft.network/localnetworkgateways"]
    ends = {r["properties"]["ipAddress"]: r["properties"]["privateLinkServiceId"].lower()
            for r in ix.resources.values() if r["type"] == "microsoft.network/privateendpoints"}
    for row in rows:
        agent, when = row.get("userAgent", ""), _time(row["createdDateTime"])
        machine = agent.split("(")[-1].rstrip(")") if "(" in agent else ""
        for gw in gateways:
            if gw["properties"]["gatewayIpAddress"] != row["ipAddress"]:
                continue
            nets = [ipaddress.ip_network(n)
                    for n in gw["properties"]["localNetworkAddressSpace"]["addressPrefixes"]]
            for flow in ix.ex["flowLogs"]:
                ms, src, dst, _sp, _dp, _proto, _dir, state = flow["flowTuple"].split(",")[:8]
                seen = datetime(1970, 1, 1) + timedelta(milliseconds=int(ms))
                if (state != "D" and ends.get(dst) in targets and abs((seen - when).total_seconds()) <= 300
                        and any(ipaddress.ip_address(src) in n for n in nets)):
                    return {"machine": machine, "address": src, "when": when.isoformat()}
    return {"machine": "", "address": rows[-1]["ipAddress"], "when": ""}


def find(ex: dict, account: str, saturday: str = "2027-01-23") -> dict:
    ix = Index(ex)
    day = date.fromisoformat(saturday)
    stops: dict[tuple, dict] = {}
    left: dict[str, str] = {}

    def leave(what: str, why: str) -> None:
        left[what] = why

    rights = [(r["roleDefinitionName"], r["principalId"], r["scope"]) for r in ex["roleAssignments"]]
    rights += [(g["memberOf"], g["objectId"], g["serverId"]) for g in ex.get("databaseGrants", [])]
    for role, principal, scope in rights:
        pid = principal.lower()
        targets = {r["id"].lower(): r for r in ix.under(scope, role)}
        here = {k: r for k, r in targets.items() if ix.account_of(r) == account}
        if pid not in ix.principals and pid not in ix.groups and pid not in ix.users:
            for r in targets.values():
                leave(f"A {role} role on {r['tags']['service']}", "the program that held it was deleted")
            continue
        if not targets:
            continue
        if pid in ix.groups or pid in ix.users:
            people = ix.members(pid) if pid in ix.groups else {pid}
            name = (ix.groups.get(pid) or ix.users.get(pid))["displayName"]
            if not any(ix.signins.get(p) for p in people):
                leave(f"{name}'s {role} role", "none of these people signed in during the last 30 days")
                continue
            for rid, r in here.items():
                date_, text = (day + timedelta(2)).isoformat(), f"on {_say(day + timedelta(2))}, at work"
                stops[(pid, rid)] = {
                    "who": f"group:{name}", "kind": "people", "caller_id": pid, "target": r, "role": role,
                    "people": len(people), "caller_account": "", "service": name, "owner": r["tags"]["owner"],
                    "matters": r["tags"]["matters"], "notice_date": date_, "notice": text}
            continue

        p = ix.principals[pid]
        managed = p["servicePrincipalType"] == "ManagedIdentity"
        app = None if managed else ix.apps.get(p["appId"].lower())
        rows = ix.signins.get(pid, [])
        good = [s for s in rows if s["status"]["errorCode"] == 0]
        first = next(iter(targets.values()))["tags"]["service"]
        subjects = [c["subject"] for c in app["federatedIdentityCredentials"]] if app else []
        repo = subjects[0].split(":")[1] if subjects else ""
        if repo and ix.repos.get(repo.lower(), {}).get("archived"):
            leave(f"{p['displayName']} ({role} on {first})", f"its repository {repo} is archived")
            continue
        if not good:
            ends = [c["endDateTime"][:10] for c in app["passwordCredentials"]] if app else []
            if ends and max(ends) < TODAY.date().isoformat():
                why = f"its secret ran out on {max(ends)}, and no sign-in has worked since"
            else:
                why = "no sign-in in the 30 days the list keeps; a job that runs once a quarter would not show"
            leave(f"{p['displayName']} ({role} on {first})", why)
            continue

        if not here:
            continue
        unlisted, place, source = False, {}, None
        if managed:
            source = ix.mi_home.get(pid)
            if source is None:
                leave(f"{p['displayName']} ({role} on {first})", "the resource that held this identity is gone")
                continue
            who, home, kind = f"mi:{source['name']}", ix.account_of(source), "identity"
        elif repo:
            who, home, kind = f"repo:{repo}", "", "release"
        else:
            who, home, kind = f"app:{p['displayName']}", ix.by_tenant.get(app["tenantId"].lower(), ""), "app"
            source = next((ix.by_ip[s["ipAddress"]] for s in good if s["ipAddress"] in ix.by_ip), None)
            if source is None:
                unlisted, place = True, _place(ix, good, here)
        for rid, r in here.items():
            managed_now = managed
            notice_date, notice = _notice(_habit(good), managed_now, day)
            named = source["tags"] if source else None
            service = named["service"] if named else p["displayName"]
            owner = named["owner"] if named else r["tags"]["owner"]
            matters = min((named or r["tags"])["matters"], r["tags"]["matters"], key=RANK.get)
            if unlisted:
                owner = "nobody; it is yours until you name one"
            stops[(p["appId"].lower(), rid)] = {
                "who": who, "kind": kind, "caller_id": p["appId"].lower(), "principal_id": pid, "target": r,
                "role": role, "caller_account": home, "service": service,
                "caller_label": source["name"] if managed else p["displayName"], "service_app": p["displayName"], "owner": owner, "matters": matters,
                "notice_date": notice_date, "notice": notice, "unlisted": unlisted, "repo": repo, **place}

    for rid, r in ix.resources.items():
        if r["type"] == "microsoft.containerservice/managedclusters" and ix.account_of(r) == account:
            stops[(rid, rid)] = {
                "who": f"cluster:{r['name']}", "kind": "cluster", "caller_id": rid, "target": r, "role": "",
                "caller_account": account, "service": r["tags"]["service"], "owner": r["tags"]["owner"],
                "matters": r["tags"]["matters"], "notice_date": day.isoformat(), "notice": "on Saturday night"}

    for flow in ex["flowLogs"]:
        _ms, src, _dst, _sp, port, _proto, _dir, state = flow["flowTuple"].split(",")[:8]
        if state == "D":
            if ipaddress.ip_address(src) in ipaddress.ip_network("10.0.0.0/8"):
                leave(f"A connection from {src} to port {port}", "it was refused, so nothing depends on it")
            else:
                leave(f"A visit from {src} to port {port}", "a scanner's address from outside, turned away")

    out = []
    for (_caller, rid), s in stops.items():
        target = s.pop("target")
        s.setdefault("unlisted", False)
        s.update({"opens": target["name"], "target_id": rid, "target_title": target["tags"]["service"],
                  "target_kind": target["type"], "account": account,
                  "id": f"{s['caller_id']}|{rid}"})
        if s["unlisted"]:
            s["evidence"] = (
                f"Two traces agree in time and target: the network log shows {s['address']} opening "
                f"{s['target_title']}, and {s['service']} signed in at the same moment. That they are one "
                "machine is an inference, not a proof." if s["when"] else
                "No service in any list sends these sign-ins. Where they come from is not known; this is an inference.")
        out.append(s)
    out.sort(key=lambda s: (not s["unlisted"], RANK[s["matters"]], s["notice_date"], s["service"], s["target_title"]))

    mine = [r for r in ix.resources.values() if ix.account_of(r) == account]
    unknown = [{"name": r["tags"]["service"], "kind": r["type"]} for r in mine
               if r["type"] not in KNOWN_KINDS | PLUMBING]
    vaults = {r["name"].lower(): r for r in mine if r["type"] == "microsoft.keyvault/vaults"}
    locks = []
    for r in mine:
        enc = r["properties"].get("encryption", {})
        if enc.get("keySource") == "Microsoft.Keyvault":
            name = enc["keyvaultproperties"]["keyvaulturi"].split("//")[1].split(".")[0].lower()
            if name in vaults:
                locks.append({"store": r["tags"]["service"], "store_id": r["id"], "store_name": r["name"],
                              "vault": vaults[name]["tags"]["service"]})
    signin_off = [r["tags"]["service"] for r in mine
                  if r["properties"].get("authConfig", {}).get("activeDirectoryAuth") == "Enabled"
                  or r["properties"].get("administrators", {}).get("administratorType") == "ActiveDirectory"]
    sub = ix.accounts[account]["subscriptionId"].lower()
    again = {
        "custom_roles": [d["roleName"] for d in ex["roleDefinitions"]
                         if any(sub in s.lower() for s in d["assignableScopes"])],
        "policies": [r["tags"]["service"] for r in mine if r["type"] == "microsoft.authorization/policyassignments"],
        "vaults": [r["tags"]["service"] for r in vaults.values()],
        "database_signin": signin_off,
    }
    return {"account": account, "saturday": saturday, "stops": out,
            "left_out": [{"what": k, "why": v} for k, v in sorted(left.items())],
            "unknown": unknown, "locks": locks, "again": again}
