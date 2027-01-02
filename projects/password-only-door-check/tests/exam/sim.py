#!/usr/bin/env python3
"""Second implementation, written from spec.md only: plays single sign-ins one by one.

usage: sim.py exports.json            prints {upn: {everyone:[stranger,user], site:[..], ready:[..]}}
"""
import copy
import ipaddress
import json
import sys

EXCHANGE = "00000002-0000-0ff1-ce00-000000000000"
UNNAMED_APP = "app-nobody-named"
REGISTER = "urn:user:registersecurityinfo"
MONDAY = "Second step for all staff"
EMERGENCY = "Emergency access accounts"
CHOICES = ("everyone", "site", "ready")
MODERN = ("browser", "mobileAppsAndDesktopClients")
OLD = ("exchangeActiveSync", "other")
CLIENT = {
    "Browser": "browser",
    "Mobile Apps and Desktop clients": "mobileAppsAndDesktopClients",
    "Exchange ActiveSync": "exchangeActiveSync",
    "IMAP4": "other",
    "POP3": "other",
    "Authenticated SMTP": "other",
}
KEYS = {"passKeyDeviceBound", "fido2SecurityKey", "windowsHelloForBusiness"}
JUDGEABLE_CONDITIONS = {"users", "applications", "clientAppTypes", "locations"}


def worst(results):
    """combine 'every way must work'"""
    results = list(results)
    if "no" in results:
        return "no"
    return "unknown" if "unknown" in results else "yes"


def best(results):
    """combine 'any try gets in'"""
    results = list(results)
    if "yes" in results:
        return "yes"
    return "unknown" if "unknown" in results else "no"


class Company:
    def __init__(self, exports):
        self.directory = exports["directory"]
        self.users = self.directory["users"]
        self.groups = {g["id"]: g for g in self.directory["groups"]}
        self.registration = {r["userPrincipalName"].lower(): r for r in exports["registration"]["value"]}
        self.policies = exports["policies"]["value"]
        self.trusted = [
            ipaddress.ip_network(r["cidrAddress"])
            for loc in exports["policies"].get("namedLocations", []) if loc.get("isTrusted")
            for r in loc["ipRanges"]
        ]
        self.signins = {}
        for s in exports["signins"]["value"]:
            self.signins.setdefault(s["userPrincipalName"].lower(), []).append(s)
        apps = {EXCHANGE, UNNAMED_APP}
        for p in self.policies:
            a = p["conditions"]["applications"]
            apps.update(x for x in a.get("includeApplications", []) + a.get("excludeApplications", []) if x != "All")
        apps.update(s["appId"] for s in exports["signins"]["value"])
        self.apps = sorted(apps)

    def member(self, gid, uid, seen=()):
        if gid in seen or gid not in self.groups:
            return False
        for m in self.groups[gid]["members"]:
            if m["@odata.type"] == "#microsoft.graph.group":
                if self.member(m["id"], uid, seen + (gid,)):
                    return True
            elif m["id"] == uid:
                return True
        return False

    def on_account(self, p, uid):
        u = p["conditions"]["users"]
        if uid in u.get("excludeUsers", []) or any(self.member(g, uid) for g in u.get("excludeGroups", [])):
            return False
        inc = u.get("includeUsers", [])
        return "All" in inc or uid in inc or any(self.member(g, uid) for g in u.get("includeGroups", []))

    def at_site(self, ip):
        a = ipaddress.ip_address(ip)
        return any(a in n for n in self.trusted)

    @staticmethod
    def place_matches(p, site):
        loc = p["conditions"].get("locations")
        if not loc:
            return True
        assert loc["includeLocations"] == ["All"]
        return not (site and "AllTrusted" in loc.get("excludeLocations", []))

    @staticmethod
    def unjudgeable(p):
        controls = p["grantControls"].get("builtInControls", [])
        extra = set(p["conditions"]) - JUDGEABLE_CONDITIONS
        return bool(extra) or any(c not in ("mfa", "block") for c in controls)

    @staticmethod
    def demand(rules, refuse):
        """(blocked, needs_second_step, needs_key) from the rules that cover one sign-in"""
        blocked = second = key = False
        for p in rules:
            g = p["grantControls"]
            if Company.unjudgeable(p):
                blocked = blocked or refuse
                continue
            controls = g.get("builtInControls", [])
            if "block" in controls:
                blocked = True
            if "mfa" in controls:
                second = True
            if "authenticationStrength" in g:
                second = key = True
        return blocked, second, key

    def signin_rules(self, rules, app, client, site):
        out = []
        for p in rules:
            c = p["conditions"]
            a = c["applications"]
            inc = a.get("includeApplications", [])
            if not ("All" in inc or app in inc) or app in a.get("excludeApplications", []):
                continue
            types = c.get("clientAppTypes", ["all"])
            if "all" not in types and client not in types:
                continue
            if self.place_matches(p, site):
                out.append(p)
        return out

    def can_register(self, rules, site, refuse):
        """may a person holding only the password set up a second step from this place"""
        hit = [p for p in rules
               if REGISTER in p["conditions"]["applications"].get("includeUserActions", [])
               and self.place_matches(p, site)]
        blocked, second, _ = self.demand(hit, refuse)
        return not blocked and not second

    # ---- one account, one choice ----
    def rules_for(self, choice, uid, capable):
        """enabled rules that include this account"""
        policies = copy.deepcopy(self.policies)
        for p in policies:
            if p["displayName"] == MONDAY and (choice != "ready" or capable):
                p["state"] = "enabled"
        if choice == "site":
            emergency = [g for g, v in self.groups.items() if v["displayName"] == EMERGENCY]
            policies.append({
                "displayName": "added register rule", "state": "enabled",
                "conditions": {
                    "users": {"includeUsers": ["All"], "excludeUsers": [], "includeGroups": [], "excludeGroups": emergency},
                    "applications": {"includeApplications": [], "excludeApplications": [], "includeUserActions": [REGISTER]},
                    "clientAppTypes": ["all"],
                    "locations": {"includeLocations": ["All"], "excludeLocations": ["AllTrusted"]},
                },
                "grantControls": {"operator": "OR", "builtInControls": ["mfa"]},
            })
        return [p for p in policies if p["state"] == "enabled" and self.on_account(p, uid)]

    def stranger_try(self, rules, reg, app, client, refuse):
        blocked, second, _ = self.demand(self.signin_rules(rules, app, client, False), refuse)
        if blocked:
            return "no"
        if not second:
            return "yes"
        if client in OLD:
            return "no"
        if reg["isMfaRegistered"]:
            if reg["isMfaCapable"]:
                return "no"
            return "unknown" if self.can_register(rules, False, refuse) else "no"
        return "yes" if self.can_register(rules, False, refuse) else "no"

    def stranger(self, rules, reg, refuse):
        tries = [(a, c) for a in self.apps for c in MODERN] + [(EXCHANGE, c) for c in OLD]
        return best(self.stranger_try(rules, reg, a, c, refuse) for a, c in tries)

    def user_way(self, rules, reg, history, way, refuse):
        app, client, site = way
        blocked, second, key = self.demand(self.signin_rules(rules, app, client, site), refuse)
        if blocked:
            return "no"
        if not second:
            return "yes"
        if client in OLD:
            return "no"
        if all((not s["isInteractive"]) or s["clientAppUsed"] == "Authenticated SMTP" for s in history):
            return "no"
        if len({s["deviceDetail"]["deviceId"] for s in history if s["deviceDetail"]["deviceId"]}) >= 5:
            return "no"
        if reg["isMfaCapable"]:
            return "yes" if (not key or KEYS & set(reg["methodsRegistered"])) else "no"
        if reg["isMfaRegistered"]:
            return "no"
        outside = self.can_register(rules, False, refuse)
        inside = self.can_register(rules, True, refuse)
        if outside and (inside or not site):
            return "yes"
        if inside:
            days = {s["createdDateTime"][:10] for s in history if self.at_site(s["ipAddress"])}
            return "yes" if len(days) >= 3 else "unknown" if days else "no"
        return "no"

    def user(self, rules, reg, history, refuse):
        if history:
            ways = {(s["appId"], CLIENT[s["clientAppUsed"]], self.at_site(s["ipAddress"])) for s in history}
            return worst(self.user_way(rules, reg, history, w, refuse) for w in sorted(ways))
        blocks, needs_key = [], False
        for app in self.apps:
            for client in MODERN:
                for site in (True, False):
                    blocked, _, key = self.demand(self.signin_rules(rules, app, client, site), refuse)
                    blocks.append(blocked)
                    needs_key = needs_key or (key and not blocked)
        if all(blocks):
            return "no"
        usable = reg["isMfaCapable"] and (not needs_key or bool(KEYS & set(reg["methodsRegistered"])))
        return "yes" if usable and not any(blocks) else "unknown"

    def answers(self):
        out = {}
        for u in self.users:
            upn = u["userPrincipalName"]
            if not u["accountEnabled"]:
                out[upn] = {c: ["no", "no"] for c in CHOICES}
                continue
            reg = self.registration[upn.lower()]
            history = self.signins.get(upn.lower(), [])
            out[upn] = {}
            for choice in CHOICES:
                rules = self.rules_for(choice, u["id"], reg["isMfaCapable"])
                pair = []
                for question in (lambda r: self.stranger(rules, reg, r),
                                 lambda r: self.user(rules, reg, history, r)):
                    ignored, refused = question(False), question(True)
                    pair.append(ignored if ignored == refused else "unknown")
                out[upn][choice] = pair
        known = {u["userPrincipalName"].lower() for u in self.users}
        for key, history in self.signins.items():
            if key not in known:
                out[history[0]["userPrincipalName"]] = {c: ["unknown", "unknown"] for c in CHOICES}
        return out


def answers(exports):
    return Company(exports).answers()


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        json.dump(answers(json.load(f)), sys.stdout, indent=1)
