"""Carries out the plan on a small SCIM directory, reads every change back, and guards the nights that follow."""
from collections import Counter
from dataclasses import replace
from datetime import timedelta

from . import check, parse
from .parse import Account, InputError

ENTERPRISE = "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
MODES = ("check", "left_only", "anyway")


class NoAnswer(Exception):
    pass


class Directory:
    """The accounts behind the four SCIM 2.0 calls the run needs. With stop_after it goes silent after that many
    changes: the next change is saved and its answer is lost, and later calls get no answer at all."""

    def __init__(self, text: str, stop_after: int | None = None):
        self.users = {f"u{i:04d}": a for i, a in enumerate(parse.directory(text), 1)}
        self.stop_after = stop_after
        self.sent = 0
        self.silent = False

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        if self.silent:
            raise NoAnswer
        code, answer = self.serve(method, path, body or {})
        if method != "GET":
            self.sent += 1
            if self.stop_after is not None and self.sent > self.stop_after:
                self.silent = True
                raise NoAnswer
        return code, answer

    def serve(self, method, path, body):
        if method == "GET" and path.startswith("/Users?filter=userName eq "):
            name = path.split('"')[1].lower()
            found = [self.show(i) for i, a in self.users.items() if a.email == name]
            return 200, {"totalResults": len(found), "Resources": found}
        if method == "POST" and path == "/Users":
            mail = body["userName"].lower()
            if any(mail == a.email or mail in a.aliases for a in self.users.values()):
                return 409, {"scimType": "uniqueness", "detail": f"{mail} is already in use"}
            i = f"u{len(self.users) + 1:04d}"
            extra = body.get(ENTERPRISE, {})
            self.users[i] = Account(mail, body.get("name", {}).get("givenName", ""), body.get("name", {}).get("familyName", ""),
                                    extra.get("employeeNumber", ""), body.get("active", True), None,
                                    parse.read_date(body.get("meta", {}).get("created", "")), (), extra.get("department", ""), "")
            return 201, self.show(i)
        i = path.removeprefix("/Users/")
        if i not in self.users:
            return 404, {"detail": "no such user"}
        if method == "PATCH":
            for op in body["Operations"]:
                if op["path"] == "active":
                    self.users[i] = replace(self.users[i], active=op["value"])
                elif op["path"] == f"{ENTERPRISE}:employeeNumber":
                    self.users[i] = replace(self.users[i], number=op["value"])
                else:
                    return 400, {"scimType": "invalidPath", "detail": op["path"]}
        return 200, self.show(i)

    def show(self, i):
        a = self.users[i]
        return {"id": i, "userName": a.email, "active": a.active, "name": {"givenName": a.first, "familyName": a.last},
                ENTERPRISE: {"employeeNumber": a.number, "department": a.department}}

    def look(self, address: str) -> dict | None:
        found = self.call("GET", f'/Users?filter=userName eq "{address}"')[1]["Resources"]
        return found[0] if found else None

    def text(self) -> str:
        return parse.write_directory(list(self.users.values()))


def as_wanted(step: dict, user: dict | None) -> bool:
    if user is None:
        return False
    match step["action"]:
        case "close":
            return not user["active"]
        case "reopen":
            return user["active"]
        case _:
            return user[ENTERPRISE]["employeeNumber"] == step["number"]


def request(step: dict, user: dict | None, day: str) -> tuple[str, str, dict]:
    if step["action"] == "create":
        return "POST", "/Users", {"userName": step["account"], "active": True,
                                  "name": {"givenName": step.get("first", ""), "familyName": step.get("last", "")},
                                  "meta": {"created": day},
                                  ENTERPRISE: {"employeeNumber": step["number"], "department": step.get("department", "")}}
    if user is None:
        raise InputError(f"{step['account']} is not in the directory any more")
    path, value = ((f"{ENTERPRISE}:employeeNumber", step["number"]) if step["action"] == "number"
                   else ("active", step["action"] == "reopen"))
    return "PATCH", f"/Users/{user['id']}", {"Operations": [{"op": "replace", "path": path, "value": value}]}


def carry_out(directory: Directory, steps: list[dict], day: str) -> dict:
    steps = [dict(s) for s in steps]
    try:
        for s in steps:
            if s["status"] in ("done", "found"):
                continue
            user = directory.look(s["account"])
            if as_wanted(s, user):
                s["status"], s["read_back"] = "found", True
                continue
            method, path, body = request(s, user, day)
            s["call"] = f"{method} {path}"
            s["status"] = "unknown"
            code, answer = directory.call(method, path, body)
            if code >= 400:
                s["status"], s["answer"] = "refused", f"{code} {answer.get('detail', '')}"
                continue
            s["answer"] = str(code)
            s["read_back"] = as_wanted(s, directory.look(s["account"]))
            s["status"] = "done" if s["read_back"] else "refused"
    except NoAnswer:
        pass
    waiting = any(s["status"] in ("waiting", "unknown") for s in steps)
    status = "stopped" if waiting else "refused" if any(s["status"] == "refused" for s in steps) else "done"
    return {"status": status, "steps": steps, "sent": directory.sent, "directory": directory.text()}


def queue(changes: list[dict]) -> list[dict]:
    return [c | {"status": "waiting", "read_back": False, "call": "", "answer": ""} for c in changes]


def first(hr, directory, day, rules, decisions, stop_after=None) -> dict:
    plan = check.evaluate(hr, directory, day, rules, decisions)
    if not plan["ready"]:
        n = plan["counts"]["wrong"]
        raise InputError(f"Not started: {n} {'account' if n == 1 else 'accounts'} would still go wrong. Fix or hold them first")
    return carry_out(Directory(directory, stop_after), queue(plan["changes"]), day)


def resume(directory: str, steps: list[dict], day: str) -> dict:
    return carry_out(Directory(directory), steps, day)


def undo(directory: str, addresses: list[str]) -> dict:
    steps = queue([{"account": a, "name": "", "action": "reopen", "why": "undo of last night"} for a in addresses])
    return carry_out(Directory(directory), steps, "")


def tomorrow(yesterday: str, directory: str, day: str, kind: str) -> str:
    """A made-up next HR file from the one in use: two leavers, or one leaver and the largest department cut off."""
    today = parse.read_date(day)
    rows = parse.hr(yesterday)
    accounts = {a.number: a for a in parse.directory(directory) if a.number and a.active}
    here = [r for r in rows if r.works(today) and r.number in accounts and r.email == accounts[r.number].email
            and not accounts[r.number].used_by]
    sizes = Counter(r.department for r in here if r.department)
    if not sizes or len(sizes) < 2:
        raise InputError("This needs at least two departments with matched accounts. Load tomorrow's HR file instead")
    cut = max(sizes, key=lambda k: (sizes[k], k))
    managers = {r.manager for r in rows}
    leavers = sorted((r for r in here if r.department != cut), key=lambda r: r.name in managers)
    leavers = {r.n for r in leavers[:2 if kind == "normal" else 1]}
    last = today - timedelta(days=1)
    rows = [replace(r, status="terminated", end=last) if r.n in leavers else r for r in rows
            if kind == "normal" or r.department != cut]
    return parse.write_hr(rows)


def shared(missing: list, kept: list) -> str:
    """What the vanished rows have in common, when nobody else in the file has it."""
    for key in ("department", "location", "manager", "type"):
        values = {getattr(r, key) for r in missing}
        if len(missing) > 1 and len(values) == 1 and (v := values.pop()) and not any(getattr(r, key) == v for r in kept):
            return (f"All {len(missing)} have the {'worker type' if key == 'type' else key} {v}, and no row with {v} is left in "
                    "the file. That looks like a cut-off export, not like leavers.")
    return ""


def settle(hr, directory, day, rules, decisions) -> tuple[dict, list[dict]]:
    """The dry run of one night. Where the files contradict each other the account is held, because nobody is there to decide.
    People whose row is gone are not held here: how many of those may close is the brake's question."""
    asks = {}
    for _ in range(5):
        plan = check.evaluate(hr, directory, day, rules, decisions, strict=False)
        missing = {c["account"] for c in plan["changes"] if c.get("reason") == "missing"}
        fresh = [f for f in plan["findings"] if {"lockout", "mixed"} & set(f["harms"]) and f["target"] not in missing]
        if not fresh:
            break
        asks |= {f["target"]: {"name": f["name"], "why": f["why"], "held": True} for f in fresh}
        now = {f["target"] for f in fresh}
        decisions = [d for d in decisions if d["target"] not in now] + [{"kind": "hold", "target": t} for t in sorted(now)]
    noted = [{"name": f["name"], "why": f["why"], "held": False} for f in plan["findings"]
             if f["cause"] in ("runs", "left_open") and f["target"] not in missing]
    noted += [{"name": x["name"], "why": f"It stays open, but {x['owner']}, who answers for it, is gone from HR. Name another owner.",
               "held": False} for x in plan["ownerless"]]
    return plan, [*asks.values(), *noted]


def night(hr, directory, day, rules, decisions, yesterday, brake, mode="check") -> dict:
    if mode not in MODES:
        raise InputError("Unknown mode")
    plan, asks = settle(hr, directory, day, rules, decisions)
    closures = [c for c in plan["changes"] if c["action"] == "close"]
    today = parse.read_date(day)
    new, old = parse.hr(hr), parse.hr(yesterday)
    numbers = {r.number for r in new}
    gone = [r for r in old if r.number not in numbers and r.works(today)]
    accounts = {a.email: a for a in parse.directory(directory)}
    absent = {c["account"] for c in closures if c["reason"] == "missing"}
    by_number = {r.number: r for r in gone}
    lost = [by_number[a.number] for e, a in accounts.items() if e in absent and a.number in by_number]
    held = {h["target"] for h in plan["held"]}
    out = {"closures": closures, "asks": asks, "shared": shared(lost, [r for r in new if r.works(today)]), "rows": len(new),
           "rows_before": len(old), "brake": brake, "steps": [], "directory": directory, "status": "stopped",
           "missing_left_open": sum(a.active and a.number in by_number and e not in absent and e not in held
                                    for e, a in accounts.items())}
    if mode == "check" and len(closures) > brake:
        return out
    todo = [c for c in plan["changes"] if mode != "left_only" or c.get("reason") != "missing"]
    return out | carry_out(Directory(directory), queue(todo), day)
