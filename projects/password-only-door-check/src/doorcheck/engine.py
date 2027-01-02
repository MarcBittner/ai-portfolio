"""The two questions, answered for one account under one set of sign-in rules."""
import ipaddress
from collections import defaultdict

REGISTER = "urn:user:registersecurityinfo"
EXCHANGE = "00000002-0000-0ff1-ce00-000000000000"
SOME_APP = "an app no rule names"
MODERN = ("browser", "mobileAppsAndDesktopClients")
OLD = ("exchangeActiveSync", "other")
KEY_METHODS = {"passKeyDeviceBound", "fido2SecurityKey", "windowsHelloForBusiness"}
EMERGENCY_GROUP = "Emergency access accounts"
CLIENTS = {"Browser": "browser", "Mobile Apps and Desktop clients": "mobileAppsAndDesktopClients",
           "Exchange ActiveSync": "exchangeActiveSync"}
UNJUDGED = ("platforms", "devices", "signInRiskLevels", "userRiskLevels", "insiderRiskLevels",
            "servicePrincipalRiskLevels", "authenticationFlows", "clientApplications")
# A phone or a pass can serve one person; this many devices on one account means several people use it.
SHARED_FROM = 5
# Seen at a site on fewer days than this: not enough to say the person is there on Monday.
REGULAR_DAYS = 3


class Company:
    def __init__(self, exports: dict):
        directory = exports["directory"]
        self.users = {u["id"]: u for u in directory["users"]}
        self.groups = {g["id"]: g for g in directory["groups"]}
        self.registration = {r["id"]: r for r in exports["registration"]["value"]}
        self.policies = exports["policies"]["value"]
        self.locations = [
            (loc["id"], loc.get("isTrusted", False),
             [ipaddress.ip_network(r["cidrAddress"]) for r in loc.get("ipRanges", [])])
            for loc in exports["policies"].get("namedLocations", [])]
        self.signins = defaultdict(list)
        for s in exports["signins"]["value"]:
            self.signins[s["userId"]].append(s)
        self.parents = defaultdict(set)
        for g in self.groups.values():
            for m in g["members"]:
                self.parents[m["id"]].add(g["id"])
        self._memo = {}
        named = {a for p in self.policies for k in ("includeApplications", "excludeApplications")
                 for a in p["conditions"].get("applications", {}).get(k, [])} - {"All", "None", "Office365"}
        seen = {s["appId"] for rows in self.signins.values() for s in rows}
        self.apps = sorted(named | seen) + [SOME_APP]
        self.emergency = next((g["id"] for g in self.groups.values() if g["displayName"] == EMERGENCY_GROUP), None)

    def groups_of(self, ident: str) -> frozenset:
        if ident not in self._memo:
            found, todo = set(), [ident]
            while todo:
                for parent in self.parents.get(todo.pop(), ()):
                    if parent not in found:
                        found.add(parent)
                        todo.append(parent)
            self._memo[ident] = frozenset(found)
        return self._memo[ident]

    def place(self, address: str) -> tuple:
        ip = ipaddress.ip_address(address)
        ids = frozenset(i for i, _, nets in self.locations if any(ip in n for n in nets))
        return ids, any(t for i, t, _ in self.locations if i in ids)

    def covers_user(self, policy: dict, ident: str) -> bool:
        who = policy["conditions"].get("users") or {}
        groups = self.groups_of(ident)
        guest = self.users.get(ident, {}).get("userType") == "Guest"
        put_out = set(who.get("excludeUsers", []))
        if ident in put_out or (guest and "GuestsOrExternalUsers" in put_out) or groups & set(who.get(
                "excludeGroups", [])):
            return False
        put_in = set(who.get("includeUsers", []))
        return bool("All" in put_in or ident in put_in or (guest and "GuestsOrExternalUsers" in put_in)
                    or groups & set(who.get("includeGroups", [])))


def _unjudged(policy: dict) -> bool:
    cond, grant = policy["conditions"], policy.get("grantControls") or {}
    who = cond.get("users") or {}
    roles = who.get("includeRoles") or who.get("excludeRoles")
    extras = grant.get("termsOfUse") or grant.get("customAuthenticationFactors")
    other_controls = set(grant.get("builtInControls", [])) - {"mfa", "block"}
    return bool(any(cond.get(k) for k in UNJUDGED) or roles or extras or other_controls)


def _matches_place(cond: dict, place: tuple) -> bool:
    where = cond.get("locations")
    if not where:
        return True
    ids, trusted = place

    def hit(wanted):
        return "All" in wanted or ("AllTrusted" in wanted and trusted) or bool(ids & set(wanted))

    return hit(where.get("includeLocations", [])) and not hit(where.get("excludeLocations", []))


def demand(company, ident, policies, place, app=None, client=None, refuses=False):
    """What all applying rules together ask: ("block" | "key" | "mfa" | None, names of the asking rules).

    app None means the action of setting up a second step. refuses says how to treat a rule
    that the exports cannot judge: as refusing, or as not applying.
    """
    need, names = None, []
    rank = {None: 0, "mfa": 1, "key": 2, "block": 3}
    for policy in policies:
        if policy["state"] != "enabled" or not company.covers_user(policy, ident):
            continue
        cond = policy["conditions"]
        apps = cond.get("applications") or {}
        if app is None:
            if REGISTER not in apps.get("includeUserActions", []):
                continue
        else:
            wanted, unwanted = apps.get("includeApplications", []), apps.get("excludeApplications", [])
            if not ("All" in wanted or app in wanted) or app in unwanted:
                continue
            kinds = cond.get("clientAppTypes") or ["all"]
            if "all" not in kinds and client not in kinds:
                continue
        if not _matches_place(cond, place):
            continue
        grant = policy.get("grantControls") or {}
        if _unjudged(policy):
            if not refuses:
                continue
            asks = "block"
        elif "block" in grant.get("builtInControls", []):
            asks = "block"
        elif grant.get("authenticationStrength"):
            asks = "key"
        elif "mfa" in grant.get("builtInControls", []):
            asks = "mfa"
        else:
            continue
        names.append(policy["displayName"])
        if rank[asks] > rank[need]:
            need = asks
    return need, names


class Account:
    def __init__(self, company: Company, ident: str):
        self.company, self.id = company, ident
        self.user = company.users.get(ident)
        self.reg = company.registration.get(ident)
        self.signins = company.signins.get(ident, [])
        first = self.signins[0] if self.signins else {}
        self.name = self.user["displayName"] if self.user else first.get("userDisplayName", "Unnamed account")
        self.upn = self.user["userPrincipalName"] if self.user else first.get("userPrincipalName", ident)
        self.listed = self.user is not None
        self.enabled = self.user["accountEnabled"] if self.user else True
        self.guest = bool(self.user) and self.user["userType"] == "Guest"
        self.admin = bool(self.reg and self.reg.get("isAdmin"))
        self.registered = bool(self.reg and self.reg.get("isMfaRegistered"))
        self.capable = bool(self.reg and self.reg.get("isMfaCapable"))
        self.has_key = bool(self.reg and KEY_METHODS & set(self.reg.get("methodsRegistered") or []))
        self.emergency = company.emergency in company.groups_of(ident)
        self.program = bool(self.signins) and all(
            s.get("isInteractive") is False or s.get("clientAppUsed") == "Authenticated SMTP" for s in self.signins)
        self.devices = len({(d.get("deviceId") or d.get("displayName")) for d in
                            (s.get("deviceDetail") or {} for s in self.signins)} - {None, ""})
        self.shared = not self.program and self.devices >= SHARED_FROM
        self.old_program = any(CLIENTS.get(s["clientAppUsed"], "other") in OLD for s in self.signins)
        self.site_days = len({s["createdDateTime"][:10] for s in self.signins if company.place(s["ipAddress"])[1]})


def _usable(account: Account, need: str) -> bool:
    return account.capable and (need != "key" or account.has_key)


def _stranger(a: Account, policies, refuses):
    """True: gets in with the password only. False: does not. None: the exports cannot say."""
    company, outside = a.company, (frozenset(), False)
    stop, stop_names = demand(company, a.id, policies, outside, refuses=refuses)
    worst = (False, "Every way in from outside is blocked or asks for a second step this stranger does not have.")
    for client in MODERN + OLD:
        for app in company.apps if client in MODERN else [EXCHANGE]:
            need, names = demand(company, a.id, policies, outside, app, client, refuses)
            rules = ", ".join(f"“{n}”" for n in names)
            if need is None:
                way = "old mail program" if client in OLD else "browser or app"
                return True, f"No switched-on rule asks anything of a {way} from outside."
            if need == "block" or client in OLD:
                continue
            if a.reg is None:
                worst = (None, "The account is not in the export of who has set up a second step.")
            elif a.capable:
                continue
            elif a.registered:
                if not stop:
                    worst = (None, f"{rules} asks for a second step, the registered one is not allowed, and the "
                                   "exports do not say whether a new one can be set up with the password alone.")
            elif not stop:
                return True, f"{rules} asks for a second step, none is set up, and no rule limits who may set one up."
            else:
                worst = (False, f"Setting up is limited by “{stop_names[0]}”.")
    return worst


def _way_in(a: Account, policies, way, refuses):
    app, client, place = way
    company = a.company
    need, names = demand(company, a.id, policies, place, app, client, refuses)
    rules = ", ".join(f"“{n}”" for n in names)
    if need is None:
        return True, "No switched-on rule asks for anything on the ways this account signed in."
    if need == "block":
        return False, f"{rules} blocks it."
    if client in OLD:
        return False, f"{rules} asks for a second step and an old mail program cannot ask for one."
    if a.program:
        return False, f"{rules} asks for a second step and a machine cannot answer a prompt."
    if a.shared:
        return False, f"{rules} asks for a second step and one phone cannot serve {a.devices} devices."
    if a.reg is None:
        return None, "The account is not in the export of who has set up a second step."
    if _usable(a, need):
        return True, f"{rules} asks for a second step and this account has one."
    if a.registered:
        return False, f"{rules} asks for a second step and the registered one does not satisfy it."
    anywhere, stop_names = demand(company, a.id, policies, (frozenset(), False), refuses=refuses)
    if not anywhere:
        return True, f"{rules} asks for a second step; it can be set up at that sign-in."
    site = next(((frozenset({i}), True) for i, trusted, _ in company.locations if trusted), None)
    at_site = demand(company, a.id, policies, site, refuses=refuses)[0] if site else "block"
    stop = f"“{stop_names[0]}” lets it be set up"
    if at_site is None and a.site_days >= REGULAR_DAYS:
        return True, f"{stop} at a company site, where this account signed in on {a.site_days} days."
    if at_site is None and a.site_days:
        return None, f"{stop} at a company site; seen there on {a.site_days} day(s) only."
    if a.guest:
        return False, f"{stop} only at a company site; a one-time pass does not work for a guest."
    return False, f"{stop} only at a company site or with a one-time pass; the help desk has to call first."


def _all_ways(a: Account, policies, refuses):
    if a.signins:
        ways = {(s["appId"], CLIENTS.get(s["clientAppUsed"], "other"), a.company.place(s["ipAddress"]))
                for s in a.signins}
        results = [_way_in(a, policies, w, refuses) for w in sorted(ways, key=str)]
        for wanted in (False, None):
            for value, why in results:
                if value is wanted:
                    return value, why
        return results[0]
    places = [(frozenset(), False)] + [(frozenset({i}), t) for i, t, _ in a.company.locations]
    needs = [demand(a.company, a.id, policies, p, app, c, refuses)[0]
             for p in places for c in MODERN for app in a.company.apps]
    if all(n == "block" for n in needs):
        return False, "Every way in is blocked."
    if "block" not in needs and a.capable and (a.has_key or "key" not in needs):
        return True, "No sign-in in 30 days; the account holds a second step that satisfies the rules."
    return None, "No sign-in in 30 days and no second step that is known to work: nobody can tell."


def answer(a: Account, policies) -> dict:
    """Both answers as "yes" / "no" / "unknown", each with the reason."""
    word = {True: "yes", False: "no", None: "unknown"}
    if not a.listed:
        why = "It appears in the sign-ins but not in the accounts export."
        return dict(stranger="unknown", user="unknown", stranger_why=why, user_why=why, unjudged=False)
    if not a.enabled:
        why = "The account is switched off."
        return dict(stranger="no", user="no", stranger_why=why, user_why=why, unjudged=False)
    out = {"unjudged": False}
    for name, fn in (("stranger", _stranger), ("user", _all_ways)):
        ignored, refused = fn(a, policies, False), fn(a, policies, True)
        if ignored[0] == refused[0]:
            value, why = ignored
        else:
            names = [p["displayName"] for p in policies if p["state"] == "enabled" and _unjudged(p)
                     and a.company.covers_user(p, a.id)]
            value, why = None, f"“{names[0]}” depends on something these exports do not hold."
            out["unjudged"] = True
        out[name], out[name + "_why"] = word[value], why
    return out
