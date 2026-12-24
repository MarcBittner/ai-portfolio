"""Dry run of an HR-driven account sync: what the rules would do, compared with who really works here."""
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from . import parse
from .parse import Account, InputError, Row
from .people import Owner, Person, group, owners

MATCHES = {"email": "Work email", "number": "Employee number", "number_email": "Employee number, then work email"}
UNKNOWN = {"suspend": "Close it", "leave": "Leave it open"}
LONGEST = timedelta(days=365)

TITLES = {
    "no_match": "Works here, but the rule cannot see it",
    "unproven": "Probably this person, but not proven",
    "two_people": "Could be one of several people",
    "wrong_number": "Carries somebody else's employee number",
    "two_rows": "Rehired, and the old HR row wins",
    "end_date": "Contract is over in HR, account still in use",
    "not_in_hr": "In use, but nobody in HR",
    "service": "Not a person, but something runs on it",
    "address_taken": "Would get somebody else's mailbox or no account",
    "left_open": "Left, but the sync does not notice",
    "runs": "Left, but something still runs as this person",
    "extra_account": "A second account of someone who works here",
}


@dataclass
class Decided:
    """The files after the reader's decisions, and what the sync must not touch."""
    rows: list[Row]
    accounts: dict[str, Account]
    owner: dict[str, Owner]
    direct: dict[str, tuple[bool, str]] = field(default_factory=dict)  # account -> should be open, why
    held: list[dict] = field(default_factory=list)
    skip: set[int] = field(default_factory=set)  # HR lines the sync does not get
    handed: set[str] = field(default_factory=set)
    corrected: dict[int, Row] = field(default_factory=dict)
    ownerless: dict[str, str] = field(default_factory=dict)  # kept account -> who answered for it and is gone


@dataclass
class Synced:
    after: dict[str, bool]
    hits: dict[str, list[tuple[Row, str]]]
    creates: list[Row]
    refused: dict[int, str]
    writes: dict[str, str]
    match: str


def workers(people: list[Person], day: date) -> dict[str, Person]:
    out = {}
    for p in people:
        for r in p.rows:
            if r.number not in out or r.works(day):
                out[r.number] = p
    return out


def decide(rows, accounts, people, owner, decisions, day, strict) -> Decided:
    d = Decided(list(rows), dict(accounts), dict(owner))
    who = workers(people, day)
    done, linked = set(), {}

    def works_here(number, target):
        p = who.get(number)
        if p is None or not p.works(day):
            raise InputError(f"{target}: the owner must be someone HR says works here")
        if d.owner.get(target) and d.owner[target].person is p:
            raise InputError(f"{target}: the owner must be another person")
        return p.current(day).name

    def answers(number, target):
        """The owner of a kept account. If the owner leaves later, the account stays and somebody has to name another."""
        p = who.get(number)
        if strict or (p and p.works(day)):
            return works_here(number, target)
        d.ownerless[target] = p.current(day).name if p else f"employee number {number}"
        return d.ownerless[target]

    def apply(x):
        kind, target = x.get("kind"), str(x.get("target", ""))
        slot = (target, kind == "handover")
        if slot in done:
            raise InputError(f"{target}: decided twice")
        done.add(slot)
        if target.startswith("new:"):
            p = who.get(target[4:])
            if p is None or not p.expected(day):
                raise InputError(f"{target[4:]}: no such person works here")
            if kind == "hold":
                d.skip.update(r.n for r in p.rows)
                d.held.append({"target": target, "name": p.current(day).name, "open": False})
            elif kind == "row":
                d.skip.update(r.n for r in overruling(p.current(day), rows, day))
            elif kind == "address":
                mail = str(x.get("email", "")).strip().lower()
                if not parse.EMAIL.fullmatch(mail):
                    raise InputError(f"'{mail[:40]}' is not an email address")
                if any((mail == a.email or mail in a.aliases) and a.number != target[4:] for a in accounts.values()) or any(
                        mail == r.email for r in d.rows if r not in p.rows):
                    raise InputError(f"{mail} is already used by another account or person")
                d.corrected[p.current(day).n] = replace(p.current(day), email=mail)
            else:
                raise InputError(f"{target}: this decision does not fit")
            return
        a, own = d.accounts.get(target), owner.get(target)
        if a is None:
            raise InputError(f"{target}: no such account")
        if kind == "hold":
            d.held.append({"target": target, "name": a.name, "open": a.active})
            for p in [own.person] if own.person else own.others:
                if own.person or not any(o.person is p for o in owner.values()):
                    d.skip.update(r.n for r in p.rows)
        elif kind == "link":
            p = who.get(str(x.get("worker", "")))
            if p is None:
                raise InputError(f"{target}: no person with that employee number")
            if id(p) in linked:
                raise InputError(f"{target}: {p.current(day).name} is already linked to {linked[id(p)]}")
            linked[id(p)] = target
            row = p.current(day)
            d.skip.update(r.n for r in p.rows if r is not row)
            d.corrected[row.n] = replace(row, email=target)
            d.accounts[target] = replace(a, number=row.number)
            d.owner[target] = Owner(p, "certain", same=["your decision"])
        elif kind == "contractor":
            name = answers(str(x.get("owner", "")), target)
            if own.person and own.grade == "certain" and own.person.works(day):
                raise InputError(f"{target}: HR says this person works here")
            until = parse.read_date(str(x.get("until", "")))
            if until is None:
                raise InputError(f"{target}: an end date is needed")
            if strict and not day < until <= day + LONGEST:
                raise InputError(f"{target}: the end date must be after {day} and at most one year away")
            d.direct[target] = (until >= day, f"on the contractor list until {until}, {name} answers for it")
            if own.person:
                d.skip.update(r.n for r in own.person.rows)
        elif kind == "service":
            name = answers(str(x.get("owner", "")), target)
            d.direct[target] = (a.active, f"kept out of the sync, {name} answers for it")
        elif kind == "left":
            if own.person and own.grade == "certain" and own.person.expected(day) and not is_extra(target, own, d.owner):
                raise InputError(f"{target}: HR says this person works here. Correct HR or take the decision on this account back first")
            d.direct[target] = (False, "you decided that it is no longer needed")
            d.owner[target] = Owner()
        elif kind == "handover":
            if not a.used_by:
                raise InputError(f"{target}: nothing is listed that runs on it")
            works_here(str(x.get("owner", "")), target)
            d.handed.add(target)
        else:
            raise InputError(f"{target}: this decision does not fit")

    # A link says which account is the main one, so the others are judged after it.
    for x in sorted(decisions, key=lambda x: x.get("kind") != "link"):
        try:
            apply(x)
        except InputError:
            # A later HR file may no longer hold a person who was decided on. The sync still has to run.
            if strict:
                raise
    d.rows = [d.corrected.get(r.n, r) for r in d.rows]
    return d


def is_extra(email: str, own: Owner, owner: dict[str, Owner]) -> bool:
    return own.person is not None and main_account(own.person, owner) != email


def main_account(p: Person, owner: dict[str, Owner]) -> str | None:
    best = [(o.grade == "certain", o.score or 99, e) for e, o in owner.items() if o.person is p]
    return max(best, key=lambda b: (b[0], b[1]))[2] if best else None


def sync(d: Decided, rules: dict, day: date) -> Synced:
    """The rules, applied the way a connector applies them: row by row, and a later row overrules an earlier one."""
    held = {h["target"] for h in d.held}
    pool = {e: a for e, a in d.accounts.items() if e not in d.direct and e not in held}
    by_number = {}
    for a in pool.values():
        if a.number:
            by_number.setdefault(a.number, a)
    ended = {r.number: r.n for r in d.rows if r.n not in d.skip and not r.works(day) and not r.starts_later(day)}
    hits, last, creates, refused, writes = defaultdict(list), {}, [], {}, {}
    taken = {x for a in d.accounts.values() for x in (a.email, *a.aliases)}
    for r in d.rows:
        if r.n in d.skip:
            continue
        a, how = None, ""
        if rules["match"] != "email":
            a, how = by_number.get(r.number), "number"
        if a is None and rules["match"] != "number":
            a, how = pool.get(r.email), "email"
        if a is not None:
            hits[a.email].append((r, how))
            if not r.starts_later(day):
                last[a.email] = (r, how)
        elif r.works(day):
            if not r.email:
                refused[r.n] = "HR has no work email"
            elif r.email in taken:
                refused[r.n] = f"{r.email} is already in use"
            else:
                taken.add(r.email)
                creates.append(r)
    after = {}
    for e, a in d.accounts.items():
        if e in d.direct:
            after[e] = d.direct[e][0]
        elif e in held:
            after[e] = a.active
        elif e in last:
            r, how = last[e]
            after[e] = r.works(day)
            # An older row with the same number would find the account by that number and close it.
            if (after[e] and how == "email" and rules["match"] == "number_email" and a.number != r.number
                    and ended.get(r.number, 0) < r.n):
                writes[e] = r.number
        elif e in hits:
            after[e] = a.active
        else:
            after[e] = a.active and rules["unknown"] == "leave"
    return Synced(after, dict(hits), creates, refused, writes, rules["match"])


def overruling(row: Row, rows: list[Row], day: date, match: str = "number_email") -> list[Row]:
    """Later HR rows that are over and that the rule would tie to this row's account. They would close it."""
    return [r for r in rows if r.n > row.n and not r.works(day) and not r.starts_later(day)
            and ((r.number == row.number and match != "email") or (r.email and r.email == row.email and match != "number"))]


def end_doubt(p: Person, a: Account, day: date) -> bool:
    r = p.current(day)
    return bool(r.status != "terminated" and r.end and r.end < day and (a.seen is None or a.seen > r.end))


def find(d: Decided, s: Synced, people: list[Person], day: date) -> list[dict]:
    of_row = {r.n: p for p in people for r in p.rows}
    held = {h["target"] for h in d.held}
    main, best = {}, {}
    for e, o in d.owner.items():
        if o.person:
            rank = (o.grade == "certain", o.score or 99)
            if id(o.person) not in best or rank > best[id(o.person)]:
                best[id(o.person)], main[id(o.person)] = rank, e
    candidates = {id(p) for e, o in d.owner.items() if d.accounts[e].active for p in o.others}
    new_for = {id(of_row[n]) for n in [r.n for r in s.creates] + list(s.refused)}
    out = []

    def add(target, name, harms, cause, **more):
        if harms:
            out.append({"target": target, "name": name, "harms": harms, "cause": cause} | more)

    for e, a in d.accounts.items():
        if e in held:
            continue
        o, p, closes = d.owner[e], d.owner[e].person, a.active and not s.after[e]
        hit = s.hits.get(e, [])
        won = next(((r, how) for r, how in reversed(hit) if not r.starts_later(day)), None)
        other = won is not None and p is not None and of_row[won[0].n] is not p
        breaks = ["stops"] if closes and a.used_by and e not in d.handed else []
        if e in d.direct:
            add(e, a.name, breaks if not d.direct[e][0] else [], "runs", person=p)
            continue
        if p and main[id(p)] != e and a.active and not (hit and not other):
            add(e, a.name, ["lockout"] if closes and a.in_use(day) else [] if closes else ["open"], "extra_account", person=p)
        elif p and p.expected(day):
            harms = ["lockout"] if closes else []
            if main[id(p)] == e and (id(p) in new_for or (other and s.after[e])):
                harms.append("mixed")
            cause = ("wrong_number" if won[1] == "number" else "address_taken") if other else (
                "two_rows" if won and not won[0].works(day) else "no_match" if o.grade == "certain" else "unproven")
            add(e, a.name, harms, cause, person=p)
        elif p:
            if a.active and s.after[e]:
                covered = other and id(of_row[won[0].n]) not in main
                add(e, a.name, [] if covered else ["open"], "left_open" if o.grade == "certain" else "unproven", person=p)
            elif not a.active and s.after[e]:
                covered = other and id(of_row[won[0].n]) not in main
                add(e, a.name, [] if covered else ["mixed"], "wrong_number", person=p)
            elif closes and end_doubt(p, a, day):
                add(e, a.name, ["lockout"], "end_date", person=p)
            elif closes and o.grade == "likely" and a.in_use(day):
                add(e, a.name, ["lockout"], "unproven", person=p)
            else:
                add(e, a.name, breaks, "runs", person=p)
        elif a.active:
            cause = "two_people" if o.grade == "two" else "service" if a.used_by or not a.last else "not_in_hr"
            harms = (["lockout"] if a.in_use(day) else breaks) if closes else ["open"]
            if o.grade == "two" and any(id(x) in new_for for x in o.others):
                harms.append("mixed")
            add(e, a.name, harms, cause, others=o.others)

    created = {r.n: r for r in s.creates}
    keys = {k for r in s.creates for k in (r.number, r.email)}
    late = [r for r in d.rows if r.n not in d.skip and not r.works(day) and (r.number in keys or r.email in keys)]
    matched = {id(of_row[r.n]): (e, r) for e, hit in s.hits.items() for r, _ in hit if r.works(day)}
    for p in people:
        if not p.works(day) or id(p) in main or id(p) in candidates:
            continue
        r = p.current(day)
        if r.n in created and (old := overruling(created[r.n], late, day, s.match)):
            add(f"new:{r.number}", r.name, ["lockout"], "two_rows", person=p, old=old[0])
        elif id(p) in matched:
            e = matched[id(p)][0]
            left_open = d.accounts[e].active and d.owner[e].person and not d.owner[e].person.expected(day)
            add(f"new:{r.number}", r.name, ["mixed", "open"] if left_open else ["mixed"], "address_taken", person=p, taken=e)
        elif r.n in s.refused:
            add(f"new:{r.number}", r.name, ["mixed"], "address_taken", person=p,
                taken=r.email if r.email in d.accounts else "")
    return out


def changes(d: Decided, s: Synced, original: dict[str, Account], day: date) -> list[dict]:
    out = []
    for e, a in d.accounts.items():
        after, hit = s.after[e], s.hits.get(e, [])
        base = {"account": e, "name": a.name}
        if a.active and not after:
            won = next((r for r, _ in reversed(hit) if not r.starts_later(day)), None)
            if e in d.direct:
                why, reason = d.direct[e][1], "left"
            elif won:
                why = f"HR line {won.n}: {won.name}, {won.status}" + (f", last day {won.end}" if won.end else "")
                reason = "left"
            else:
                why, reason = "no HR row matches", "missing"
            out.append(base | {"action": "close", "why": why, "reason": reason, "seen": str(a.seen or "")})
        elif not a.active and after:
            out.append(base | {"action": "reopen", "why": d.direct[e][1] if e in d.direct else
                               f"HR line {hit[-1][0].n}: {hit[-1][0].name} works here"})
        number = s.writes.get(e) or a.number
        if after and number != original[e].number:
            out.append(base | {"action": "number", "number": number,
                               "why": f"writes employee number {number}, so that a new address or name no longer matters"})
    for r in s.creates:
        out.append({"account": r.email, "name": r.name, "action": "create", "number": r.number, "first": r.first,
                    "last": r.last, "department": r.department, "why": f"HR line {r.n}: works here, has no account"})
    # Accounts of leavers that were used last are closed first: if the run stops halfway, those doors are shut.
    order = {"close": 0, "number": 1, "reopen": 2, "create": 3}
    out.sort(key=lambda c: (c.get("seen", ""), c["account"]), reverse=True)
    out.sort(key=lambda c: order[c["action"]])
    return out


def why(f: dict, d: Decided, s: Synced, day: date) -> str:
    """One or two sentences: what happens to this account, and what in the files causes it."""
    p = f.get("person")
    r = p.current(day) if p else None
    a = d.accounts.get(f["target"])
    hit = s.hits.get(f["target"], [])
    won = next((x for x, _ in reversed(hit) if not x.starts_later(day)), None)
    closed = "The sync closes the account" if "lockout" in f["harms"] else "The account stays open"
    second = ""
    if p and "mixed" in f["harms"]:
        new = next((x for x in s.creates if x in p.rows or x.number == r.number), None)
        no = next((v for n, v in s.refused.items() if any(x.n == n for x in p.rows)), "")
        second = (f" It also makes a second, empty account {new.email}." if new else
                  f" It also tries to make a new account and is refused: {no}." if no else "")
    match f["cause"]:
        case "no_match":
            gap = []
            if a.number != r.number:
                gap.append(f"the account has {'no employee number' if not a.number else 'number ' + a.number}")
            if a.email != r.email:
                gap.append(f"HR has the address {r.email or '(blank)'}")
            return f"{closed}, because no HR row matches: {' and '.join(gap)}.{second}"
        case "unproven":
            return (f"HR line {r.n} is probably the same person ({', '.join(d.owner[f['target']].same)}), but no employee number "
                    f"or address ties them. {closed}.{second}")
        case "two_people":
            names = ", ".join(f"{x.current(day).name} ({x.current(day).number})" for x in f["others"])
            return f"The files fit more than one person equally well: {names}. {closed}."
        case "wrong_number":
            return (f"The account carries employee number {a.number}, which belongs to {won.name} in HR line {won.n} ({won.status}). "
                    + ("The sync closes this account in that name." if "lockout" in f["harms"]
                       else "The two are now tied together, and the next change in HR hits the wrong one.") + second)
        case "two_rows" if f.get("old"):
            return (f"There is no account yet, so the sync makes one. But HR line {f['old'].n} ({f['old'].name}, {f['old'].status}) "
                    "has the same number or address and comes later. It closes the new account the next night.")
        case "two_rows":
            return (f"HR has {len(p.rows)} rows for this person. The {won.status} row in line {won.n} comes after the active one "
                    f"and overrules it.{second}")
        case "end_date":
            return f"HR says the contract ended on {r.end}. The last sign-in was {a.seen or 'not recorded'}. The sync closes the account."
        case "service":
            return (f"{'Used by: ' + a.used_by + '. ' if a.used_by else ''}No person in HR stands behind it. "
                    + ("The sync closes it, and this stops." if "lockout" in f["harms"] else "It stays open and nobody answers for it."))
        case "not_in_hr":
            return (f"Last sign-in {a.seen or 'not recorded'}, and no HR row fits. "
                    + ("The sync closes the account." if "lockout" in f["harms"] else
                       "It stays open. Nobody answers for it and it has no end date."))
        case "address_taken":
            t = f.get("taken")
            if t:
                o = d.owner[t].person
                own = f"{d.accounts[t].name}{'' if o and o.expected(day) else ', who left'}"
                return (f"{t} belongs to {own}. " + (
                    f"{r.name} would get that account, with the old mail and groups." if r.n not in s.refused
                    else f"The directory refuses a new account for {r.name}."))
            if a is None:
                return f"No account can be made: {s.refused.get(r.n, 'the address is taken')}."
            return f"HR line {won.n} ({won.name}) has this address too and overrules {a.name}.{second}"
        case "left_open":
            return (f"HR says {r.status}{f', last day {r.end}' if r.end else ''}, but the rule does not tie that row to this account. "
                    "The account stays open.")
        case "runs":
            return f"Closing the account is right, but it stops: {a.used_by}."
        case "extra_account":
            return f"It looks like a second account of {r.name}. The sync ties only one account to a person. {closed}."


def options(f: dict, day: date) -> list[dict]:
    p, hold = f.get("person"), {"kind": "hold", "label": "Hold: change nothing yet"}
    row = p.current(day) if p else None

    def link(x, label=None):
        r = x.current(day)
        return {"kind": "link", "worker": r.number, "label": label or f"Same person as {r.name} ({r.number})"}
    contractor = {"kind": "contractor", "label": "Contractor: name an owner and an end date"}
    service = {"kind": "service", "label": "Keep it open: name an owner"}
    left = {"kind": "left", "label": "Not needed: close it"}
    match f["cause"]:
        case "no_match":
            return [link(p, f"Tie to {row.name} ({row.number})"), hold]
        case "unproven":
            return [link(p), contractor, left, hold]
        case "two_people":
            return [link(x) for x in f["others"]] + [contractor, left, hold]
        case "wrong_number":
            return [link(p, f"Put {row.number} on this account"), hold]
        case "two_rows" if f.get("old"):
            return [{"kind": "row", "label": f"Use the active row ({row.number})"}, hold]
        case "two_rows":
            return [link(p, f"Use the active row ({row.number})"), hold]
        case "end_date":
            return [contractor | {"label": "Extended: name an owner and an end date"}, left | {"label": "Really over: close it"}, hold]
        case "not_in_hr":
            return [contractor, service, left, hold]
        case "service":
            return [service, left, hold]
        case "address_taken" if f["target"].startswith("new:"):
            return [{"kind": "address", "label": "Give a new address"}, hold]
        case "address_taken":
            return [link(p, f"Tie to {row.name} ({row.number})"), hold]
        case "left_open":
            return [left | {"label": "Close it"}, hold]
        case "runs":
            return [{"kind": "handover", "label": "Moved: name who took it over"}, hold]
        case "extra_account":
            return [service, left, hold]


def facts(f: dict, d: Decided, original: dict[str, Account], day: date) -> dict:
    a = original.get(f["target"])
    out = {"account": None, "hr": []}
    if a:
        out["account"] = {"Address": a.email, "Name": a.name, "Employee number": a.number or "blank",
                          "Department": a.department or "blank", "Created": str(a.created or "blank"),
                          "Last sign-in": str(a.seen or "blank"), "Used by": a.used_by}
    for p in [f["person"]] if f.get("person") else f.get("others", []):
        out["hr"] += [{"Line": r.n, "Name": r.name, "Employee number": r.number, "Work email": r.email or "blank",
                       "Status": f"{r.type}, {r.status}", "Start": str(r.start or "blank"), "Last day": str(r.end or ""),
                       "Department": r.department or "blank"} for r in p.rows]
    return out


def tally(findings: list[dict]) -> dict:
    c = Counter(h for f in findings for h in f["harms"])
    return {"wrong": len(findings), "lockout": c["lockout"], "open": c["open"], "mixed": c["mixed"], "stops": c["stops"]}


def busiest_day(rows: list[Row], day: date) -> int:
    ends = Counter(r.end for r in rows if r.end and day - timedelta(days=365) <= r.end < day)
    return max(ends.values(), default=0)


def evaluate(hr: str, directory: str, day: str, rules: dict, decisions: list[dict], strict: bool = True) -> dict:
    when = parse.read_date(day)
    if when is None:
        raise InputError("The run needs a date")
    if rules["match"] not in MATCHES or rules["unknown"] not in UNKNOWN:
        raise InputError("Unknown rule")
    rows, listed = parse.hr(hr), parse.directory(directory)
    original = {a.email: a for a in listed}
    people = group(rows, when)
    owner = owners(people, listed)
    d = decide(rows, original, people, owner, decisions, when, strict)

    compare, mine = [], None
    for match in MATCHES:
        for unknown in UNKNOWN:
            r = {"match": match, "unknown": unknown}
            s = sync(d, r, when)
            found = find(d, s, people, when)
            compare.append(r | tally(found) | {"current": r == rules, "names": {f["target"]: f["name"] for f in found}})
            if r == rules:
                mine = (s, found)
    s, found = mine
    now = next(c for c in compare if c["current"])
    best = min(compare, key=lambda c: (c["wrong"], c["lockout"]))
    advice = None
    if best["wrong"] < now["wrong"]:
        advice = {k: best[k] for k in ("match", "unknown", "wrong")} | {
            "fixes": [n for t, n in now["names"].items() if t not in best["names"]],
            "adds": [n for t, n in best["names"].items() if t not in now["names"]]}
    order = list(TITLES)
    weight = {"lockout": 0, "mixed": 1, "open": 2, "stops": 3}
    found.sort(key=lambda f: (weight[f["harms"][0]], order.index(f["cause"])))
    findings = [{"target": f["target"], "name": f["name"], "harms": f["harms"], "cause": f["cause"],
                 "title": TITLES[f["cause"]], "why": why(f, d, s, when), "options": options(f, when),
                 "grade": d.owner[f["target"]].grade if f["target"] in d.owner else "",
                 "facts": facts(f, d, original, when)} for f in found]
    moves = changes(d, s, original, when)
    return {
        "counts": tally(found), "ready": not found, "accounts": len(listed), "hr_rows": len(rows),
        "open_accounts": sum(a.active for a in listed),
        "compare": [{k: v for k, v in c.items() if k != "names"} for c in compare], "advice": advice,
        "findings": findings, "changes": moves, "held": d.held,
        "workers": [{"number": p.current(when).number, "name": p.current(when).name,
                     "department": p.current(when).department} for p in people if p.works(when)],
        "ownerless": [{"name": d.accounts[e].name, "owner": n} for e, n in d.ownerless.items() if e in d.direct and d.direct[e][0]],
        "busiest_day": busiest_day(rows, when),
        "hr_corrections": [{"line": n, "name": r.name, "number": r.number, "email": r.email}
                           for n, r in sorted(d.corrected.items())
                           if next(x for x in rows if x.n == n).email != r.email],
    }
