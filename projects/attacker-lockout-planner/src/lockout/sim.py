"""Plays a containment plan against an attacker who reacts to each step at once.

After each step the attacker uses everything that still works to take back what is within reach. What is left at
the end is what the plan did not close.
"""
import json
import re
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from urllib.parse import unquote

from . import iam
from .iam import many

STEP_MINUTES = 2
SESSION_MINUTES = 720  # the longest an assumed-role session can last
TOKEN_MINUTES = {"azure": 90, "gcp": 60}
MAX_STEPS = 80
MAX_THINGS = 100
WAITS = (60, 90)
READS = re.compile(r"(Get|List|Describe|Head|Lookup|BatchGet|Decrypt)")
# Rights that make new rights. The page does not follow them, it only names who has them.
UNFOLLOWED = ("iam:CreateUser", "iam:CreateRole", "iam:PutUserPolicy", "iam:AttachUserPolicy", "iam:PutRolePolicy",
            "iam:AttachRolePolicy")


class InputError(ValueError):
    pass


@dataclass
class Case:
    account: str
    users: dict
    roles: dict
    keys: dict
    secrets: dict
    hosts: dict
    azure: dict
    gcp: dict
    services: list
    known: set
    now: datetime
    leaked: str
    held: list = field(default_factory=list)
    seen: dict = field(default_factory=dict)
    made_keys: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    decided: dict = field(default_factory=dict)


@dataclass
class Item:
    kind: str
    name: str
    step: int
    ends: int | None = None
    via: tuple = ()
    key: str = ""
    version: int = 0

    @property
    def row(self) -> str:
        return f"{'user' if self.kind == 'key' else self.kind}:{self.name}"


def moment(text, what: str) -> datetime:
    try:
        t = datetime.fromisoformat(str(text))
    except ValueError:
        raise InputError(f"{what}: '{str(text)[:40]}' is not a date and time.") from None
    if t.tzinfo is None:
        raise InputError(f"{what}: '{str(text)[:40]}' needs a time zone, for example a Z at the end.")
    return t


def session_end(text, now: datetime) -> int:
    """Minutes left. CloudTrail writes 'Jun 12, 2026, 3:05:30 PM', always in UTC."""
    for form in ("%b %d, %Y, %I:%M:%S %p", "%b %d, %Y %I:%M:%S %p"):
        try:
            end = datetime.strptime(str(text), form).replace(tzinfo=UTC)
            break
        except ValueError:
            continue
    else:
        end = moment(text, "Trail, expiration")
    return int((end - now).total_seconds() // 60)


def read(name: str, text: str) -> dict:
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(f"{name}: not valid JSON, line {e.lineno}: {e.msg}.") from None
    except RecursionError:
        raise InputError(f"{name}: nested too deeply.") from None
    if not isinstance(doc, dict):
        raise InputError(f"{name}: expected one JSON object.")
    try:
        json.dumps(doc, ensure_ascii=False).encode()
    except UnicodeEncodeError:
        raise InputError(f"{name}: contains a broken character.") from None
    return doc


def listing(doc: dict, where: str, key: str, must: tuple, required=False) -> list[dict]:
    rows = doc.get(key)
    if rows is None and not required:
        return []
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise InputError(f"{where}: {key} must be a list of objects.")
    if len(rows) > (5000 if key == "Records" else MAX_THINGS):
        raise InputError(f"{where}: {key} is too long for this demo.")
    for n, r in enumerate(rows, 1):
        for m in must:
            if not isinstance(r.get(m), str) or not r[m].strip():
                raise InputError(f"{where}: {key} number {n} has no {m}.")
    return rows


def policy(doc, where: str) -> list[dict]:
    if isinstance(doc, str):
        doc = read(where, unquote(doc))
    if not isinstance(doc, dict):
        raise InputError(f"{where}: a policy document is missing.")
    return [s for s in many(doc.get("Statement")) if isinstance(s, dict)]


def load(docs: dict[str, str]) -> Case:
    d, t, e = read("IAM export", docs["iam"]), read("Trail", docs["trail"]), read("Estate", docs["estate"])
    warnings = []
    managed = {}
    for p in listing(d, "IAM export", "Policies", ("Arn",)):
        for v in many(p.get("PolicyVersionList")):
            if isinstance(v, dict) and v.get("IsDefaultVersion"):
                managed[p["Arn"]] = policy(v.get("Document"), f"IAM export, policy {p['Arn']}")
    groups = {g["GroupName"]: g for g in listing(d, "IAM export", "GroupDetailList", ("GroupName",))}

    def statements(owner: dict, inline: str, who: str) -> list[dict]:
        out = []
        for p in listing(owner, f"IAM export, {who}", inline, ()):
            out += policy(p.get("PolicyDocument"), f"IAM export, {who}")
        for p in listing(owner, f"IAM export, {who}", "AttachedManagedPolicies", ("PolicyArn",)):
            if p["PolicyArn"] in managed:
                out += managed[p["PolicyArn"]]
            else:
                warnings.append(f"{who}: the policy {p['PolicyArn']} is not in the export, so it counts as full access.")
                out.append({"Effect": "Allow", "Action": "*", "Resource": "*"})
        if owner.get("PermissionsBoundary"):
            warnings.append(f"{who}: the permissions boundary is not read, so real access may be smaller.")
        return out

    users, roles, account = {}, {}, None
    for u in listing(d, "IAM export", "UserDetailList", ("UserName", "Arn"), True):
        who = f"user {u['UserName']}"
        rights = statements(u, "UserPolicyList", who)
        for g in many(u.get("GroupList")):
            if isinstance(g, str) and g in groups:
                rights += statements(groups[g], "GroupPolicyList", f"group {g}")
        users[u["UserName"]] = {"arn": u["Arn"], "rights": rights, "denied": False}
        account = account or iam.account_of(u["Arn"])
    for r in listing(d, "IAM export", "RoleDetailList", ("RoleName", "Arn"), True):
        who = f"role {r['RoleName']}"
        trust = {"Version": "2012-10-17",
                 "Statement": policy(r.get("AssumeRolePolicyDocument"), f"IAM export, trust of {who}")}
        roles[r["RoleName"]] = {"arn": r["Arn"], "rights": statements(r, "RolePolicyList", who), "trust": trust,
                                "denied": False, "revoked": -1}
        account = account or iam.account_of(r["Arn"])
    keys = {k["AccessKeyId"]: {"user": k["UserName"], "active": k.get("Status", "Active") == "Active"}
            for k in listing(d, "IAM export", "AccessKeys", ("UserName", "AccessKeyId"), True)}

    leaked = e.get("leaked_key")
    if not isinstance(leaked, str) or leaked not in keys:
        raise InputError("Estate: leaked_key must be one of the AccessKeyId values in the IAM export.")
    if keys[leaked]["user"] not in users:
        raise InputError("IAM export: the leaked key belongs to a user that is not in UserDetailList.")
    now = moment(e.get("now"), "Estate, now")
    if not 2000 <= now.year < 3000:
        raise InputError("Estate, now: the year is not usable.")
    known = {str(a) for a in many(e.get("known_accounts"))} | {account}
    secrets = {}
    for s in listing(e, "Estate", "secrets", ("name",)):
        opens = s.get("opens") if isinstance(s.get("opens"), dict) else {}
        secrets[s["name"]] = {"kind": str(opens.get("kind", "other")), "target": str(opens.get("name", "")), "version": 0}
    hosts = {h["name"]: h | {"network": "open", "running": True, "captured": None}
             for h in listing(e, "Estate", "hosts", ("name", "id", "role", "subnet"))}
    azure = {a["name"]: a | {"assigned": True} for a in listing(e, "Estate", "azure_apps", ("name", "app_id", "scope"))}
    gcp = {g["name"]: g | {"enabled": True} for g in listing(e, "Estate", "gcp_service_accounts", ("name", "project"))}
    services = [{"name": s["name"], "needs": [str(n) for n in many(s.get("needs"))],
                 "minutes": s["redeploy_minutes"] if isinstance(s.get("redeploy_minutes"), int) else 0}
                for s in listing(e, "Estate", "services", ("name",))]
    c = Case(account or "", users, roles, keys, secrets, hosts, azure, gcp, services, known, now, leaked, warnings=warnings)
    follow(c, listing(t, "Trail", "Records", ("eventName",), True))
    return c


def follow(c: Case, records: list[dict]):
    """What the trail shows the leaked key and everything it opened actually did."""
    mine = {c.leaked: "leaked key"}
    users = {c.leaked: c.keys[c.leaked]["user"]}
    unread = {}
    c.held.append(Item("key", c.keys[c.leaked]["user"], 0, key=c.leaked, via=("leaked key",)))
    c.seen["user:" + c.keys[c.leaked]["user"]] = "The leaked key belongs to this user."
    for r in sorted(records, key=lambda r: str(r.get("eventTime", ""))):
        who = r.get("userIdentity") if isinstance(r.get("userIdentity"), dict) else {}
        used = who.get("accessKeyId")
        if not isinstance(used, str) or used not in mine or r.get("errorCode"):
            continue
        ask = r.get("requestParameters") if isinstance(r.get("requestParameters"), dict) else {}
        got = r.get("responseElements") if isinstance(r.get("responseElements"), dict) else {}
        name, at = r["eventName"], str(r.get("eventTime", ""))[11:16]
        source, missed = mine[used], None
        if name == "AssumeRole":
            arn, cred = str(ask.get("roleArn", "")), got.get("credentials")
            role = arn.split("/")[-1]
            if role not in c.roles or iam.account_of(arn) not in (None, c.account):
                missed = arn
            elif isinstance(cred, dict) and isinstance(cred.get("accessKeyId"), str):
                mine[cred["accessKeyId"]] = f"{role} session"
                left = session_end(cred.get("expiration"), c.now)
                c.held.append(Item("role", role, 0, ends=left, via=(source,)))
                c.seen["role:" + role] = f"Session opened at {at} with the {source}."
            else:
                missed = arn
        elif name in ("GetSessionToken", "GetFederationToken"):
            cred = got.get("credentials")
            if isinstance(cred, dict) and isinstance(cred.get("accessKeyId"), str):
                mine[cred["accessKeyId"]] = f"session token of {users.get(used, 'the key')}"
        elif name == "CreateAccessKey":
            made = got.get("accessKey") if isinstance(got.get("accessKey"), dict) else {}
            kid, user = made.get("accessKeyId"), str(made.get("userName", ""))
            if not isinstance(kid, str) or user not in c.users:
                missed = user
            else:
                users[kid] = user
                mine[kid] = f"key made for {user}"
                c.keys.setdefault(kid, {"user": user, "active": True})
                c.made_keys[kid] = at
                c.held.append(Item("key", user, 0, key=kid, via=(source,)))
                c.seen["user:" + user] = f"New key {kid} made at {at} with the {source}."
        elif name == "UpdateAssumeRolePolicy":
            role = str(ask.get("roleName", ""))
            if role in c.roles:
                c.seen["role:" + role] = f"Trust changed at {at} with the {source}."
            else:
                missed = role
        elif name == "GetSecretValue":
            secret = str(ask.get("secretId", "")).split(":secret:")[-1]
            secret = secret if secret in c.secrets else re.sub(r"-\w{6}$", "", secret)
            if secret in c.secrets:
                c.held.append(Item("secret", secret, 0, via=(source,)))
                c.seen["secret:" + secret] = f"Read at {at} with the {source}."
            else:
                missed = secret
        elif name == "StartSession":
            host = next((n for n, h in c.hosts.items() if h["id"] == ask.get("target")), None)
            if host:
                c.held.append(Item("host", host, 0, via=(source,)))
                c.seen["host:" + host] = f"Shell opened at {at} with the {source}."
            else:
                missed = str(ask.get("target", ""))
        elif not READS.match(name):
            missed = ""
        if missed is not None:
            unread.setdefault((name, missed), f"The trail shows {name}{' on ' + missed if missed else ''} at {at} with the {source}. "
                              "This page cannot follow it. Check it by hand.")
    c.warnings += list(unread.values())[:20]
    if len(unread) > 20:
        c.warnings.append(f"{len(unread) - 20} more kinds of calls in the trail are not followed either.")


class World:
    def __init__(self, case: Case):
        def fresh(d):
            return {k: dict(v) for k, v in d.items()}

        # Policies do not change during a run, so only what a step can change is copied.
        self.c = replace(case, users=fresh(case.users), roles=fresh(case.roles), keys=fresh(case.keys), secrets=fresh(case.secrets),
                         hosts=fresh(case.hosts), azure=fresh(case.azure), gcp=fresh(case.gcp),
                         held=[replace(i) for i in case.held])
        self.items: dict[str, Item] = {}
        self.minute, self.step = 0, 0
        self.lost_keys: set[str] = set()
        self.lost_trusts: dict[str, dict] = {}
        self.put_out: dict[str, list] = {}
        for i in sorted(self.c.held, key=lambda i: i.ends if i.ends is not None else 10**9):
            self.items[i.row + i.key] = i
        self.expand()

    def valid(self, i: Item) -> bool:
        c = self.c
        if i.kind == "key":
            return c.keys[i.key]["active"] and not c.users[i.name]["denied"]
        if i.kind == "role":
            r = c.roles[i.name]
            return not r["denied"] and i.step >= r["revoked"] and self.minute < i.ends
        if i.kind == "secret":
            return c.secrets[i.name]["version"] == i.version
        if i.kind == "host":
            return c.hosts[i.name]["running"] and c.hosts[i.name]["network"] != "cut"
        if i.kind == "github":
            return any(s["kind"] == "github" and s["target"] == i.name and s["version"] == i.version
                       for s in c.secrets.values())
        if i.kind == "azure":
            return c.azure[i.name]["assigned"] and self.minute < i.ends
        return c.gcp[i.name]["enabled"] and self.minute < i.ends

    def live(self) -> list[Item]:
        return [i for i in self.items.values() if self.valid(i)]

    def gain(self, kind: str, name: str, via: Item | str, minutes: int | None = None, key="", version=0) -> bool:
        ends = None if minutes is None else self.minute + minutes
        old = self.items.get(f"{'user' if kind == 'key' else kind}:{name}{key}")
        if old and self.valid(old):
            if ends is not None:
                old.ends, old.step = max(old.ends, ends), self.step
            return False
        path = (via,) if isinstance(via, str) else (*via.via, self.label(via))
        new = Item(kind, name, self.step, ends, path[-6:], key, version)
        self.items[new.row + key] = new
        return self.valid(new)

    def label(self, i: Item) -> str:
        words = {"key": "key of {}", "role": "{} session", "secret": "secret {}", "host": "shell on {}",
                 "github": "GitHub {}", "azure": "Azure {}", "gcp": "GCP {}"}
        return words[i.kind].format(i.name)

    def expand(self):
        for _ in range(60):
            if not any([self.reach(i) for i in self.live()] + [self.outside()]):
                return

    def outside(self) -> bool:
        """Accounts nobody recognises count as the attacker's own."""
        new = False
        for name, r in self.c.roles.items():
            for s in iam.trust_allows(r["trust"]):
                for p in iam.aws_principals(s):
                    acct = iam.account_of(p)
                    if p == "*" or (acct and acct not in self.c.known):
                        new |= self.gain("role", name, f"outside account {acct or 'of anybody'}", SESSION_MINUTES)
        return new

    def reach(self, i: Item) -> bool:
        c, new = self.c, False
        if i.kind in ("key", "role"):
            me = c.users[i.name] if i.kind == "key" else c.roles[i.name]
            new |= self.use_rights(i, me)
        elif i.kind == "host":
            role = c.hosts[i.name]["role"]
            if role in c.roles:
                new |= self.gain("role", role, i, SESSION_MINUTES)
        elif i.kind == "secret":
            s = c.secrets[i.name]
            if s["kind"] in TOKEN_MINUTES and s["target"] in getattr(c, s["kind"]):
                new |= self.gain(s["kind"], s["target"], i, TOKEN_MINUTES[s["kind"]])
            elif s["kind"] == "github":
                new |= self.gain("github", s["target"], i, version=s["version"])
        elif i.kind == "github":
            for name, r in c.roles.items():
                if iam.trusts_repository(r["trust"], i.name):
                    new |= self.gain("role", name, i, SESSION_MINUTES)
        return new

    def use_rights(self, i: Item, me: dict) -> bool:
        c, new = self.c, False

        def can(action: str, on: str) -> bool:
            key = (me["arn"], action, on)
            if key not in c.decided:
                c.decided[key] = iam.allows(me["rights"], action, on)
            return c.decided[key]

        for u in c.users.values():
            if u["denied"] and (can("iam:DeleteUserPolicy", u["arn"]) or can("iam:PutUserPolicy", u["arn"])):
                u["denied"] = False
                new = True
        for name, r in c.roles.items():
            named = asked = False
            for s in iam.trust_allows(r["trust"]):
                for p in iam.aws_principals(s):
                    named |= p == me["arn"]
                    asked |= p == "*" or (iam.is_account(p) and iam.account_of(p) == c.account)
            if named or (asked and can("sts:AssumeRole", r["arn"])):
                new |= self.gain("role", name, i, SESSION_MINUTES)
            if (r["denied"] or r["revoked"] >= 0) and (can("iam:DeleteRolePolicy", r["arn"]) or can("iam:PutRolePolicy", r["arn"])):
                r["denied"], r["revoked"] = False, -1
                new = True
            if name in self.lost_trusts and can("iam:UpdateAssumeRolePolicy", r["arn"]):
                r["trust"] = self.lost_trusts.pop(name)
                new = True
        for name, s in c.secrets.items():
            if can("secretsmanager:GetSecretValue", f"arn:aws:secretsmanager:any-region:{c.account}:secret:{name}-AbCdEf"):
                new |= self.gain("secret", name, i, version=s["version"])
        for name, h in c.hosts.items():
            machine = f"arn:aws:ec2:any-region:{c.account}:instance/{h['id']}"
            if not h["running"] and can("ec2:StartInstances", machine):
                h["running"] = new = True
            acl = f"arn:aws:ec2:any-region:{c.account}:network-acl/{h.get('network_acl', 'acl')}"
            undo = {"closed": ("ec2:ModifyInstanceAttribute", machine), "cut": ("ec2:DeleteNetworkAclEntry", acl)}
            if h["network"] in undo and can(*undo[h["network"]]):
                h["network"], new = "open", True
            if h["running"] and h["network"] == "open" and can("ssm:StartSession", machine):
                new |= self.gain("host", name, i)
        for user in sorted(self.lost_keys):
            if can("iam:CreateAccessKey", c.users[user]["arn"]):
                kid = f"new key after step {self.step}"
                c.keys[kid] = {"user": user, "active": True}
                self.lost_keys.discard(user)
                new |= self.gain("key", user, i, key=kid)
        return new

    def cleaned(self, role: str) -> dict:
        """One command replaces the whole trust, so it has to leave out each party an earlier step removed."""
        trust = self.c.roles[role]["trust"]
        for who in self.put_out[role]:
            trust = without(trust, who)
        return trust

    def apply(self, act: dict):
        self.step += 1
        self.minute += act["minutes"]
        c, verb, name = self.c, act["verb"], act["name"]
        if verb == "keysoff":
            for i in self.items.values():
                if i.kind == "key" and i.name == name:
                    c.keys[i.key]["active"] = False
            self.lost_keys.add(name)
        elif verb == "denyuser":
            c.users[name]["denied"] = True
        elif verb == "deny":
            c.roles[name]["denied"] = True
        elif verb == "revoke":
            c.roles[name]["revoked"] = self.step
        elif verb == "untrust":
            self.lost_trusts.setdefault(name, deepcopy(c.roles[name]["trust"]))
            self.put_out.setdefault(name, []).append(act["who"])
            c.roles[name]["trust"] = self.cleaned(name)
        elif verb == "rotate":
            c.secrets[name]["version"] += 1
        elif verb == "capture":
            h = c.hosts[name]
            h["captured"] = h["captured"] or ("kept" if h["running"] and h["network"] == "open" else "lost")
        elif verb == "isolate":
            c.hosts[name]["network"] = "closed" if c.hosts[name]["network"] == "open" else c.hosts[name]["network"]
        elif verb == "cut":
            c.hosts[name]["network"] = "cut"
        elif verb == "stop":
            c.hosts[name]["running"] = False
            c.hosts[name]["captured"] = c.hosts[name]["captured"] or "lost"
        elif verb == "unassign":
            c.azure[name]["assigned"] = False
        elif verb == "disable":
            c.gcp[name]["enabled"] = False
        self.expand()


def without(trust: dict, who: str) -> dict:
    """The trust policy with one party taken out: an account number, 'anybody', 'github' or a user's ARN."""
    keep = []
    for s in many(trust.get("Statement")):
        s, p = dict(s), s.get("Principal")
        if who == "anybody" and (p == "*" or (isinstance(p, dict) and "*" in many(p.get("AWS")))):
            continue
        if isinstance(p, dict):
            p = {k: [x for x in many(v) if not (k == "AWS" and (iam.account_of(str(x)) == who or x == who))
                     and not (who == "github" and "token.actions.githubusercontent.com" in str(x))] for k, v in p.items()}
            p = {k: v[0] if len(v) == 1 else v for k, v in p.items() if v}
            if not p:
                continue
            s["Principal"] = p
        keep.append(s)
    # AWS refuses a trust policy without a statement.
    nobody = {"Effect": "Deny", "Principal": "*", "Action": "sts:AssumeRole"}
    return trust | {"Statement": keep or [nobody]}


def run(c: Case, plan: list[str]) -> dict:
    from . import actions

    offered = actions.catalogue(c)
    if len(plan) > MAX_STEPS:
        raise InputError(f"A plan can have at most {MAX_STEPS} steps.")
    for p in plan:
        if p not in offered:
            raise InputError(f"The step '{p[:80]}' does not fit this estate. Remove it and pick one from the list.")
    w = World(c)
    able = sorted({f"{i.name} may use {', '.join(powers)}. The attacker could give itself rights that this page does not follow."
                   for i in w.live() if i.kind in ("key", "role")
                   if (powers := may(c, (c.users if i.kind == "key" else c.roles)[i.name], UNFOLLOWED))})
    frames, steps, ever = [snapshot(w)], [], set()
    ever |= set(frames[0])
    for p in plan:
        act = offered[p]
        if act["verb"] == "untrust":
            who = [*w.put_out.get(act["name"], []), act["who"]]
            act = act | {"commands": actions.trust_commands(act["name"], w.c.roles[act["name"]]["trust"], *who)}
        w.apply(act)
        now = snapshot(w)
        frames.append(now)
        ever |= set(now)
        aimed = act["aims"]
        undone = now[aimed]["why"] if aimed in now and act["verb"] not in ("capture",) else ""
        steps.append({"id": p, **{k: act[k] for k in ("label", "about", "commands", "breaks", "minutes")},
                      "clock": clock(c, w.minute), "undone": undone, "aims": aimed, "closed_by": None})
    for n, s in enumerate(steps, 1):
        # A step that did not hold on its own may still be finished by a later one.
        if s["undone"] and s["aims"] not in frames[-1]:
            s["closed_by"] = 1 + max(i for i, f in enumerate(frames) if i >= n and s["aims"] in f)
    order = ("user", "role", "host", "secret", "github", "azure", "gcp")
    rows = [{"id": r, "kind": r.split(":")[0], "name": r.split(":", 1)[1], "seen": c.seen.get(r, ""),
             "cells": [{"held": r in f, "why": f[r]["why"] if r in f else ""} for f in frames]}
            for r in sorted(ever, key=lambda r: (order.index(r.split(":")[0]), r))]
    out_from = next((n for n in range(len(frames)) if not any(frames[n:])), None)
    evidence = [{"host": n, "state": h["captured"] or "open"} for n, h in w.c.hosts.items() if f"host:{n}" in ever]
    locked = not frames[-1]
    return {"rows": rows, "steps": steps, "locked_out": locked, "held_now": len(frames[-1]), "ways": len(rows),
            "locked_at": clock(c, w.minute if out_from is None else minute_at(steps, out_from)) if locked else None,
            "locked_minutes": minute_at(steps, out_from) if locked else None, "evidence": evidence,
            "start": clock(c, 0), "warnings": c.warnings + able, "gate": gate(w, locked, evidence, ever)}


def may(c: Case, me: dict, powers: tuple) -> list[str]:
    """Which of these rights reach beyond the identity's own name."""
    return [a for a in powers if iam.allows(
        me["rights"], a, f"arn:aws:iam::{c.account}:{'role' if 'Role' in a else 'user'}/somebody-else")]


def minute_at(steps: list[dict], n: int) -> int:
    return sum(s["minutes"] for s in steps[:n])


def clock(c: Case, minute: int) -> str:
    return f"{c.now + timedelta(minutes=minute):%H:%M}"


def snapshot(w: World) -> dict:
    out = {}
    for i in w.live():
        path = " → ".join((*i.via, w.label(i)))
        if i.kind in ("role", "azure", "gcp"):
            why = f"{path}, valid until {clock(w.c, i.ends)} or longer" if i.ends else path
        elif i.kind == "host" and w.c.hosts[i.name]["network"] == "closed":
            why = f"{path}, opened before the group changed and still connected"
        elif i.kind == "secret" and i.version:
            why = f"{path}, the new value"
        else:
            why = path
        if i.row not in out:
            out[i.row] = {"why": why}
    return out


def gate(w: World, locked: bool, evidence: list, ever: set) -> list[dict]:
    """What has to be true before the estate goes back to production, read from the state after the plan."""
    c, checks = w.c, []

    def check(ok, title, detail):
        checks.append({"ok": bool(ok), "title": title, "detail": detail})

    check(locked, "The attacker holds nothing", "See the last column of the table." if not locked else
          "Nothing in the last column is held.")
    left = [k for k, v in c.keys.items() if v["active"] and not c.users.get(v["user"], {}).get("denied")
            and (k in c.made_keys or k.startswith("new key"))]
    check(not left, "Keys the attacker made are off", ", ".join(left) or "None is active.")
    odd = sorted({f"{n} trusts {iam.account_of(p) or 'anybody'}" for n, r in c.roles.items()
                  for s in iam.trust_allows(r["trust"]) for p in iam.aws_principals(s)
                  if p == "*" or (iam.account_of(p) and iam.account_of(p) not in c.known)})
    check(not odd, "No role trusts an account you do not know", "; ".join(odd) or "Trusts name known accounts only.")
    lost = [e["host"] for e in evidence if e["state"] != "kept"]
    check(not lost, "Memory of entered hosts was captured in time", ", ".join(lost) or "Captured before the host changed.")
    shells = [e["host"] for e in evidence]
    check(not shells, "Entered hosts are rebuilt", f"Rebuild {', '.join(shells)} from a clean image. This page cannot see "
          "a rebuild, so it stays open." if shells else "No host was entered.")
    wide = []
    for n, r in (*c.roles.items(), *c.users.items()):
        powers = may(c, r, ("iam:CreateAccessKey", "iam:UpdateAssumeRolePolicy", *UNFOLLOWED))
        if powers:
            wide.append(f"{n} may use {', '.join(powers)} on everything")
        if c.secrets and iam.allows(r["rights"], "secretsmanager:GetSecretValue",
                                    f"arn:aws:secretsmanager:any-region:{c.account}:secret:some-other-AbCdEf"):
            wide.append(f"{n} may read each secret in the account")
    check(not wide, "No identity can hand out access or read each secret", "; ".join(wide) or "None found in the export.")
    check(False, f"CloudTrail records since {clock(c, 0)} are checked", "The attacker could act until your steps took hold. Load the "
          "new records and look for new keys, users and trusts. Check code repositories and images by hand. This page cannot see that.")
    return checks
