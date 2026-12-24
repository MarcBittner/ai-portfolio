"""What a rule change does to records, certificates and money, and who may switch on the release date."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from itertools import combinations

from .records import Event, Resolution, Rule, in_order, resolve

TEST_VALID_DAYS = 30
MINUTES = {"withdraw": 30, "money": 45, "held": 10}
LIVE = Rule(False, False, False)


@dataclass(frozen=True)
class Partner:
    name: str
    notice_days: int = 10
    told_on: date | None = None
    ask_before_withdrawal: bool = False
    agreed: bool = False


@dataclass(frozen=True)
class Plan:
    rule: Rule
    partners: list[Partner]
    today: date
    release: date
    hours: float


def listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def day(d: date) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def add_working_days(start: date, n: int) -> date:
    d = start
    while n > 0 or d.weekday() > 4:
        d += timedelta(days=1)
        if d.weekday() < 5 and n > 0:
            n -= 1
    return d


def proven(cert: Event, record: list[Event]) -> bool:
    """A certificate needs a passed test on the same phone, within 30 days, with no board swap since."""
    cert_at = datetime.fromisoformat(cert.at)
    ok = False
    for ev in record:
        if ev.id == cert.id:
            return ok
        if ev.kind == "repair":
            ok = False
        elif ev.kind == "test":
            fresh = cert_at - datetime.fromisoformat(ev.at) <= timedelta(days=TEST_VALID_DAYS)
            ok = ev.result == "pass" and fresh
    return False


def _by_record(events: list[Event], got: Resolution) -> dict[str, list[Event]]:
    out = defaultdict(list)
    for ev in events:
        if ev.id in got.record:
            out[got.record[ev.id]].append(ev)
    return out


def _facts(events: list[Event], got: Resolution) -> dict[str, set[str]]:
    facts = {"proven": set(), "second_credit": set(), "credited_before": set()}
    for record in _by_record(events, got).values():
        credits = 0
        for ev in record:
            if ev.kind == "certificate" and proven(ev, record):
                facts["proven"].add(ev.id)
            if ev.kind in ("credit", "refused") and credits:
                facts["second_credit" if ev.kind == "credit" else "credited_before"].add(ev.id)
            credits += ev.kind == "credit"
    return facts


def _components(pairs: list[list[str]]) -> list[set[str]]:
    out: list[set[str]] = []
    for keys in pairs:
        joined, rest = set(keys), []
        for c in out:
            if c & joined:
                joined |= c
            else:
                rest.append(c)
        out = [*rest, joined]
    return out


def _clusters(events: list[Event], old: Resolution, new: Resolution) -> list[list[Event]]:
    """Events whose old and new records touch each other; only those in which an event moves."""
    moved = [e for e in events if old.record.get(e.id) != new.record.get(e.id)]
    touched = {("o", old.record[e.id]) for e in moved if e.id in old.record}
    touched |= {("n", new.record[e.id]) for e in moved if e.id in new.record}
    parent: dict = {}

    def root(k):
        parent.setdefault(k, k)
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    keys = {}
    for e in events:
        ks = [(s, got.record[e.id]) for s, got in (("o", old), ("n", new)) if e.id in got.record]
        ks = ks or [("held", e.id)]
        for k in ks[1:]:
            parent[root(k)] = root(ks[0])
        keys[e.id] = ks[0]
    hot = {root(k) for k in touched}
    out = defaultdict(list)
    for e in events:
        r = root(keys[e.id])
        if r in hot:
            out[r].append(e)
    return list(out.values())


def _records(old_n: int, new_n: int, held: int) -> str:
    if held:
        return f"{held} event{'s' * (held > 1)} held for a person"
    if new_n != old_n:
        return f"{old_n} record{'s' * (old_n > 1)} become{'s' * (old_n == 1)} {new_n}"
    return f"events move between {old_n} records"


def _title(row: dict) -> str:
    for key, text in (("owed", "Credit refused by mistake"), ("paid_twice", "Credit paid twice"),
                      ("withdraw", "Certificate without proof"), ("held", "Misread IMEI or unclear repair"),
                      ("gained", "Certificate gets its proof")):
        if row[key]:
            return text
    return "Record number changes"


def _phone(cluster: list[Event], old: Resolution, new: Resolution, facts_old, facts_new) -> dict:
    olds = {old.record[e.id] for e in cluster if e.id in old.record}
    news = {new.record[e.id] for e in cluster if e.id in new.record}
    held = [e for e in cluster if e.id in new.held]
    row = {
        "id": cluster[0].id,
        "records": _records(len(olds), len(news), len(held)),
        "partners": sorted({e.partner for e in cluster}),
        "moved_partners": sorted({e.partner for e in cluster if old.record.get(e.id) != new.record.get(e.id)}),
        "retired": sorted(olds - news),
        "withdraw": [], "gained": [], "paid_twice": [], "owed": [],
        "held": [{"event": e.id, "why": new.held[e.id]} for e in held],
        "contradictions_live": sum(e.id in old.contradictions for e in cluster),
        "contradictions_new": sum(e.id in new.contradictions for e in cluster),
        # A dismantled phone that comes back is a fact the new rule may uncover. A second record is the rule's doing.
        "new_splits": sum(
            e.id in new.contradictions and e.id not in old.contradictions and e.id not in new.held
            and new.record[e.id] == f"R-{e.id}" for e in cluster),
        "events": [],
    }
    for e in cluster:
        item = {"event": e.id, "partner": e.partner, "amount": e.amount}
        if e.id in new.held:
            pass
        elif e.kind == "certificate":
            was, now = e.id in facts_old["proven"], e.id in facts_new["proven"]
            if was != now:
                row["withdraw" if was else "gained"].append(item)
        elif e.id in facts_new["second_credit"] - facts_old["second_credit"]:
            row["paid_twice"].append(item)
        elif e.id in facts_old["credited_before"] - facts_new["credited_before"]:
            row["owed"].append(item)
        row["events"].append({
            "id": e.id, "at": e.at, "partner": e.partner, "kind": e.kind, "imei": e.imei, "read": e.read,
            "old_imei": e.old_imei, "result": e.result, "amount": e.amount,
            "live": old.record.get(e.id), "new": new.record.get(e.id),
            "why": new.held.get(e.id) or new.why.get(e.id, ""),
            "live_problem": old.contradictions.get(e.id), "new_problem": new.contradictions.get(e.id),
        })
    row["title"] = _title(row)
    return row


def _gate(group: dict, partners: dict[str, Partner], plan: Plan) -> None:
    earliest, reasons = plan.today, []
    for name in group["told_needed"]:
        p = partners[name]
        free = add_working_days(p.told_on or plan.today, p.notice_days)
        earliest = max(earliest, free)
        if p.told_on is None:
            reasons.append(f"{name} has not been told that record numbers change. Its contract asks for "
                           f"{p.notice_days} working days, so {day(free)} if you tell them today.")
        elif free > plan.release:
            reasons.append(f"{name} was told on {day(p.told_on)}. Its {p.notice_days} working days "
                           f"end on {day(free)}.")
    for name in sorted({c["partner"] for c in group["withdraw"]}):
        if partners[name].ask_before_withdrawal and not partners[name].agreed:
            n = sum(c["partner"] == name for c in group["withdraw"])
            reasons.append(f"{name} must agree before {n} certificate{'s' * (n > 1)} can be withdrawn.")
    if len(group["partners"]) > 1 and reasons:
        reasons.append(f"{listed(group['partners'])} share changed phones, so they switch together.")
    group["earliest"] = earliest.isoformat()
    if group["new_splits"]:
        n = group["new_splits"]
        group["verdict"] = "worse"
        reasons = [f"This rule splits phones that the live rule keeps whole. It opens {n} second "
                   f"record{'s' * (n > 1)} that {'do' if n > 1 else 'does'} not exist today."]
    else:
        group["verdict"] = "hold" if reasons else "go"
    group["reasons"] = reasons


def _spend_hours(groups: list[dict], minutes: float) -> None:
    ready = [g for g in groups if g["verdict"] == "go"]
    # Groups that need no hands go first, so the exhaustive choice stays small.
    paid = sorted((g for g in ready if g["minutes"]), key=lambda g: -g["per_week"])
    best: tuple = (0.0, 0, 0.0)
    chosen: tuple = ()
    if len(paid) <= 12:
        for n in range(1, len(paid) + 1):
            for pick in combinations(paid, n):
                cost = sum(g["minutes"] for g in pick)
                score = (sum(g["per_week"] for g in pick), sum(len(g["partners"]) for g in pick), -cost)
                if cost <= minutes and score > best:
                    best, chosen = score, pick
    else:
        left, picked = minutes, []
        for g in paid:
            if g["minutes"] <= left:
                picked.append(g)
                left -= g["minutes"]
        chosen = tuple(picked)
    picked_ids = {id(g) for g in chosen}
    used = sum(g["minutes"] for g in chosen)
    for g in paid:
        if id(g) not in picked_ids:
            g["verdict"] = "hours"
            if g["minutes"] > minutes:
                g["reasons"] = [f"Its corrections take {g['minutes'] / 60:.1f} h. "
                                f"The team has {minutes / 60:.1f} h."]
            else:
                g["reasons"] = [f"Its corrections take {g['minutes'] / 60:.1f} h and "
                                f"{(minutes - used) / 60:.1f} h are left. The hours go first to the partners "
                                "that lose the most money by waiting."]


def _money(groups_or_phones) -> float:
    return round(sum(c["amount"] for g in groups_or_phones for k in ("paid_twice", "owed") for c in g[k]), 2)


def _variants(events: list[Event], live: Resolution, chosen: Rule) -> list[dict]:
    named = [("Live rule", LIVE), ("Repairs only", Rule(True, False, False)),
             ("Labels only", Rule(False, True, False)), ("Check digit only", Rule(False, False, True)),
             ("All three", Rule())]
    if chosen not in [r for _, r in named]:
        named.insert(4, ("Your selection", chosen))
    out = []
    for name, rule in named:
        got = resolve(events, rule)
        kinds = list(got.contradictions.values())
        out.append({
            "name": name, "selected": rule == chosen, "contradictions": len(kinds),
            "second_records": sum("second record" in k for k in kinds),
            "after_scrap": sum("dismantled" in k for k in kinds),
            "bad_digit": sum("check digit" in k for k in kinds),
            "held": len(got.held),
            "moved": sum(live.record.get(e.id) != got.record.get(e.id) for e in events),
        })
    return out


def _answer(groups: list[dict], unchanged: list[str], plan: Plan) -> str:
    if not groups:
        return "Nothing changes. This rule gives every event the record it has today."
    go = [p for g in groups if g["verdict"] == "go" for p in g["partners"]]
    wait = [p for g in groups if g["verdict"] != "go" for p in g["partners"]]
    if not go:
        text = f"Not yet for the {len(wait)} partners it changes." if len(wait) > 1 else f"Not yet for {wait[0]}."
    else:
        text = f"Yes for {listed(go)}." + (f" Not yet for {listed(wait)}." if wait else "")
    if unchanged:
        text += f" Nothing changes for {listed(unchanged)}."
    return text


def review(events: list[Event], plan: Plan) -> dict:
    events = in_order(events)
    terms = {p.name: p for p in plan.partners}
    names = sorted({e.partner for e in events})
    assumed = [n for n in names if n not in terms]
    for n in assumed:
        terms[n] = Partner(n)
    live, new = resolve(events, LIVE), resolve(events, plan.rule)
    facts_live, facts_new = _facts(events, live), _facts(events, new)
    phones = [_phone(c, live, new, facts_live, facts_new) for c in _clusters(events, live, new)]
    phones.sort(key=lambda p: (-_money([p]), -len(p["withdraw"])))
    span = (datetime.fromisoformat(events[-1].at) - datetime.fromisoformat(events[0].at)).days if events else 0
    weeks = max(1.0, span / 7)

    groups = []
    for members in _components([p["partners"] for p in phones]):
        mine = [p for p in phones if p["partners"][0] in members]
        g = {"partners": sorted(members), "phones": [p["id"] for p in mine],
             "told_needed": sorted({n for p in mine for n in p["moved_partners"]})}
        for k in ("withdraw", "gained", "paid_twice", "owed", "held", "retired"):
            g[k] = [x for p in mine for x in p[k]]
        for k in ("contradictions_live", "contradictions_new", "new_splits"):
            g[k] = sum(p[k] for p in mine)
        g["minutes"] = (len(g["withdraw"]) * MINUTES["withdraw"] + len(g["held"]) * MINUTES["held"]
                        + (len(g["paid_twice"]) + len(g["owed"])) * MINUTES["money"])
        g["money"] = _money([g])
        g["per_week"] = round(g["money"] / weeks, 2)
        _gate(g, terms, plan)
        groups.append(g)
    _spend_hours(groups, plan.hours * 60)
    groups.sort(key=lambda g: (["go", "hours", "hold", "worse"].index(g["verdict"]), -g["per_week"]))
    changed = {n for g in groups for n in g["partners"]}
    unchanged = [n for n in names if n not in changed]
    return {
        "answer": _answer(groups, unchanged, plan), "groups": groups, "unchanged": unchanged, "phones": phones,
        "assumed": assumed, "events": len(events), "weeks": round(weeks, 1),
        "records_live": len(set(live.record.values())), "records_new": len(set(new.record.values())),
        "hours_used": round(sum(g["minutes"] for g in groups if g["verdict"] == "go") / 60, 2),
        "variants": _variants(events, live, plan.rule), "minutes": MINUTES,
    }
