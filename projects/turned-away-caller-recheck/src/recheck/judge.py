"""Decides a call by trying every reading the caller's words allow.

A turn-down stands only when every reading ends in a turn-down and no needed fact was assumed.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import product
from math import prod

from .calls import REASONS, RULES, Call
from .dates import Span, add_months, add_years
from .reader import FIELDS, Found, birthday_18

QUESTIONS = {
    "when": "What was the exact date of the accident?",
    "where": "In which state did it happen?",
    "born": "What is the injured person's date of birth?",
    "lawyer": "Does a lawyer have this case right now?",
    "hurt": "Was the injured person hurt at all, even days later?",
    "owner": "Did a city, county, state or school own the vehicle or the property?",
    "fault": "Who does the caller say caused it, and by how much?",
    "kind": "What kind of accident was it?",
}
OPTIONS = {
    "where": {c: r["name"] for c, r in RULES.items()} | {"other": "Another state"},
    "lawyer": {"now": "Yes, a lawyer has it now", "none": "No lawyer now"},
    "hurt": {"hurt": "Yes, hurt", "none": "No, nobody hurt"},
    "owner": {"private": "No, privately owned", "city": "City", "county": "County", "state": "State", "school": "School",
              "federal": "Federal"},
    "fault": {"0": "The other side", "part": "Shared", "100": "The caller alone"},
    "kind": {"vehicle": "Vehicle crash", "fall": "Fall", "something else": "Something else"},
}
UNKNOWN_DAYS = 24
MAX_TRIES = 60_000


class BadAnswer(ValueError):
    pass


@dataclass
class Fact:
    values: list
    said: bool                      # False: assumed, nobody said it
    others: list = field(default_factory=list)  # what an assumed fact could also be


@dataclass(frozen=True)
class End:
    outcome: str                    # callback, lawyer or declined
    code: str
    deadline: date | None = None
    text: str = ""
    cite: str = ""
    due_now: bool = False


def nice(d: date) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def nice_span(first: date, last: date) -> str:
    if first == last:
        return nice(first)
    if (first.year, first.month) == (last.year, last.month):
        return f"{first:%B} {first.day} to {last.day}, {first.year}"
    return f"{nice(first)} to {nice(last)}"


def _years(n: int) -> str:
    return "1 year" if n == 1 else f"{n} years"


def notice_end(day: date, n: dict) -> date:
    return day + timedelta(days=n["days"]) if "days" in n else add_months(day, n["months"])


def _notice_text(n: dict) -> str:
    return f"{n['days']} days" if "days" in n else f"{n['months']} months"


def decide(day: date, state: str, owner: str, kind: str, lawyer: str, fault, hurt: str, b18: date | None, as_of: date) -> End:
    if lawyer == "now":
        return End("declined", "has_lawyer", text="A lawyer has this case now.")
    if hurt == "none":
        return End("declined", "no_injury", text="The caller says nobody was hurt.")
    if kind not in ("vehicle", "fall"):
        what = "The caller never says what kind of accident it was" if kind == "unknown" else f"This is about {kind}"
        return End("lawyer", "outside", text=f"{what}. The rules here cover vehicle crashes and falls only.")
    if state == "other":
        return End("lawyer", "outside", text="The accident was in a state that is not in the rule table.")
    if fault == 100:
        return End("declined", "at_fault", text="The caller says they caused it alone.")
    rule = RULES[state]
    name, years, why = rule["name"], rule["suit_years"], ""
    older = rule.get("older_rule")
    if older and day <= older["through"]:
        years, why = older["years"], " " + older["why"]
    suit, cite = add_years(day, years), rule["suit_cite"]
    minor = b18 is not None and b18 > day
    text = f"{name} gives {_years(years)} to file suit.{why}"

    def still_open(deadline: date, words: str, source: str, due_now: bool = False) -> End:
        if rule["fault_bar"] and isinstance(fault, int) and fault >= rule["fault_bar"]:
            return End("lawyer", "fault_bar", deadline, f"{words} But {fault} percent of the blame would bar the case in {name} "
                       "if a court agreed. Only a lawyer can weigh that.", rule["fault_cite"])
        return End("callback", "open", deadline, words, source, due_now)

    def over(end: End) -> End:
        """The time is up. A ticket or a charge against the other driver may still have moved it."""
        if kind == "vehicle" and rule.get("ticket_years") and as_of <= add_years(suit, rule["ticket_years"]):
            return End("lawyer", "ticket", suit, f"{text} That has passed, but {rule['ticket_note']} A lawyer must check.",
                       rule["ticket_cite"])
        return end

    if owner != "private":
        notice = rule["public"].get(owner)
        if not notice:
            return End("lawyer", "outside", text=f"{'A federal' if owner == 'federal' else 'A public'} owner in {name} "
                       "has notice rules that are not in this table.")
        end = notice_end(day, notice)
        words = f"A {owner} owns it. {name} wants " + (
            f"the suit itself within {_notice_text(notice)}." if notice.get("suit")
            else f"written notice within {_notice_text(notice)}, long before the suit itself.")
        if as_of <= end:
            if notice.get("may_be_shorter"):
                words += " " + notice["may_be_shorter"]
            return still_open(end, words, notice["cite"], bool(notice.get("may_be_shorter")))
        if as_of <= suit or minor:
            return End("lawyer", "late_notice", end, f"{words} That ended on {nice(end)}. Some late notices are still "
                       "allowed, and only a lawyer can judge that.", notice["cite"])
        return over(End("declined", "too_old", end, words, notice["cite"]))
    if minor and rule["minor"] == "tolled":
        suit = add_years(b18, years)
        text = f"The injured person was under 18, so {name}'s {_years(years)} start on the 18th birthday."
        cite = f"{cite} and {rule['minor_cite']}"
    if as_of <= suit:
        return still_open(suit, text, cite)
    if minor and rule["minor"] == "lawyer":
        return End("lawyer", "minor", suit, f"{text} That has passed, but the injured person was under 18.", rule["minor_cite"])
    return over(End("declined", "too_old", suit, text, cite))


def _answer(name: str, raw):
    if name in ("when", "born"):
        try:
            return date.fromisoformat(str(raw))
        except ValueError:
            raise BadAnswer("Enter a full date.") from None
    if name not in OPTIONS or str(raw) not in OPTIONS[name]:
        raise BadAnswer("Pick one of the listed answers.")
    return {"0": 0, "100": 100}.get(str(raw), str(raw))


def gather(call: Call, found: list[Found], answers: dict) -> dict[str, Fact]:
    got = {f: [] for f in FIELDS}
    for item in found:
        got[item.field] += [v for v in item.value if v not in got[item.field]]
    facts = {}
    facts["when"] = Fact(got["when"], bool(got["when"]))
    if not got["when"]:
        facts["when"].values = [Span(d, d) for d in (call.called - timedelta(days=182 * k) for k in range(UNKNOWN_DAYS))]
    if got["where"]:
        facts["where"] = Fact(got["where"], True)
    else:
        every = [*RULES, "other"]
        facts["where"] = Fact([call.form_state] if call.form_state in RULES else every, False, every)
    kinds = got["kind"]
    outside = [k for k in kinds if k not in ("vehicle", "fall")]
    facts["kind"] = Fact(outside[:1] or kinds or ["unknown"], bool(kinds))
    facts["owner"] = Fact(got["owner"] or ["private"], bool(got["owner"]))
    lawyer = ["none"] if "now" not in got["lawyer"] else ["now"] if set(got["lawyer"]) == {"now"} else ["now", "none"]
    facts["lawyer"] = Fact(lawyer, bool(got["lawyer"]))
    if not got["lawyer"] and call.reason == "has_lawyer":
        facts["lawyer"].values = ["none", "now"]
    facts["hurt"] = Fact(got["hurt"] or ["hurt"], bool(got["hurt"]))
    if not got["hurt"] and call.reason == "no_injury":
        facts["hurt"].values = ["hurt", "none"]
    facts["fault"] = Fact(got["fault"] or [0], bool(got["fault"]))
    if not got["fault"] and call.reason == "at_fault":
        facts["fault"].values = [0, 100]
    facts["born"] = _born(call, got)
    for name, raw in answers.items():
        if name not in QUESTIONS:
            raise BadAnswer("That question is not part of this check.")
        value = _answer(name, raw)
        if name in ("when", "born") and value > call.called:
            raise BadAnswer("That date is after the call.")
        if name in ("when", "born") and value.year < 1900:
            raise BadAnswer("That date is too long ago.")
        if name == "when":
            value = Span(value, value)
        elif name == "born":
            value = ("exact", add_years(value, 18))
        facts[name] = Fact([value], True)
    return facts


def _born(call: Call, got: dict) -> Fact:
    """Values are ("adult",), ("exact", 18th birthday), ("then"|"now", age) or ("newborn",): a child of unknown age."""
    who = got["who"]
    values = list(got["age"])
    if "child" in who and not values:
        values = [("adult",), ("newborn",)]
    if "child" not in who and "adult" not in who and call.born:
        values.append(("exact", add_years(call.born, 18)))
    elif "child" in who and "self" in who and call.born:
        values.append(("exact", add_years(call.born, 18)))
    if values:
        return Fact(values, True)
    return Fact([("adult",)], "adult" in who, [("newborn",)])


def _birthdays(value: tuple, day: date, called: date) -> list[date | None]:
    if value[0] == "adult":
        return [None]
    if value[0] == "exact":
        return [value[1]]
    if value[0] == "newborn":
        return [add_years(day, 18)]
    if value[1] >= 18:
        # "He is 19" today says nothing about the day of an accident years ago.
        return [None] if value[0] == "then" else list(birthday_18("now", value[1], day, called))
    return list(dict.fromkeys(birthday_18(value[0], value[1], day, called)))


def _days(spans: list[Span]) -> list[date]:
    return sorted({s.start + timedelta(days=i) for s in spans for i in range(min((s.end - s.start).days, 1200) + 1)})


ORDER = ("lawyer", "hurt", "kind", "where", "when", "born", "owner", "fault")


def _try_all(facts: dict[str, Fact], call: Call, as_of: date) -> list[tuple[dict, date, End]]:
    out = []
    days = _days(facts["when"].values)
    rest = [n for n in ORDER if n != "when"]
    if len(days) * prod(len(facts[n].values) for n in rest) > MAX_TRIES:
        raise BadAnswer("This call gives too many different dates and facts to weigh. Keep the part about one accident.")
    for combo in product(*(facts[n].values for n in rest)):
        c = dict(zip(rest, combo, strict=True))
        for day in days:
            for i, b18 in enumerate(_birthdays(c["born"], day, call.called)):
                out.append((c | {"born": (*c["born"], i)}, day,
                            decide(day, c["where"], c["owner"], c["kind"], c["lawyer"], c["fault"], c["hurt"], b18, as_of)))
    return out


def _is_open(facts: dict[str, Fact], name: str) -> bool:
    f = facts[name]
    if name == "when":
        return not f.said or len(_days(f.values)) > 1
    if name == "born":
        return len(f.values) > 1 or f.values[0][0] in ("then", "now")
    return len(f.values) > 1


def _matters(tries: list, name: str) -> bool:
    """True when changing this fact alone, with the rest held, changes whether the turn-down stands."""
    seen: dict = {}
    for c, day, end in tries:
        full = c | {"when": day}
        key = tuple(str(v) for k, v in sorted(full.items()) if k != name)
        seen.setdefault(key, set()).add(end.outcome == "declined")
    return any(len(v) > 1 for v in seen.values())


def _kind(end: End) -> tuple:
    return end.outcome, end.code, end.text


def _branches(tries: list, facts: dict, as_of: date) -> list[dict]:
    out = []
    varied = [n for n in ORDER if n != "when" and (len(facts[n].values) > 1 or (n == "born" and _is_open(facts, n)))]
    groups: dict = {}
    for c, day, end in tries:
        groups.setdefault(tuple(str(c[n]) for n in varied), []).append((c, day, end))
    for rows in groups.values():
        run: list = []
        for row in [*rows, None]:
            if run and (row is None or _kind(row[2]) != _kind(run[-1][2])):
                first, last = run[0], run[-1]
                end = first[2]
                out.append({
                    "from": first[1].isoformat() if facts["when"].said else None,
                    "to": last[1].isoformat() if facts["when"].said else None,
                    "given": [_say(n, first[0][n]) for n in varied],
                    "outcome": end.outcome, "code": end.code, "text": end.text, "cite": end.cite,
                    "deadline": end.deadline.isoformat() if end.deadline else None,
                    "deadline_to": last[2].deadline.isoformat() if last[2].deadline else None,
                    "days_left": (end.deadline - as_of).days if end.deadline else None})
                run = []
            if row:
                run.append(row)
    unique = []
    for b in out:
        if b not in unique:
            unique.append(b)
    return unique if facts["when"].said else []


def _say(name: str, value) -> str:
    if name == "born":
        return {"adult": "an adult", "exact": "the birth date on the form", "newborn": "a child"}.get(value[0]) or \
            f"aged {value[1]}, 18th birthday {'as early' if value[2] == 0 else 'as late'} as possible"
    if name == "fault":
        words = {"part": "shared blame", 100: "the caller alone to blame", 0: "not to blame"}
        return words.get(value, f"{value} percent to blame")
    if name == "lawyer":
        return "a lawyer on it now" if value == "now" else "no lawyer now"
    if name == "hurt":
        return "hurt" if value == "hurt" else "nobody hurt"
    if name == "owner":
        return "privately owned" if value == "private" else f"{value} owned"
    if name == "where":
        return OPTIONS["where"].get(value, value)
    return str(value)


def _also_ask(facts: dict, call: Call, as_of: date) -> list[str]:
    out = []
    states = facts["where"].values
    if not facts["owner"].said and facts["when"].said and len(states) == 1 and states[0] in RULES:
        rule, day = RULES[states[0]], _days(facts["when"].values)[0]
        city = rule["public"].get("city")
        if city and city.get("suit"):
            pass
        elif city:
            end = notice_end(day, city)
            passed = "That date has passed, so a yes means a lawyer reads it today." if end < as_of else "That comes first."
            out.append(f"Ask who owned the vehicle or the property. If a city owned it, notice was due by {nice(end)}. {passed}"
                       if end < as_of else
                       f"Ask who owned the vehicle or the property. If a city owned it, notice is due by {nice(end)}. {passed}")
        else:
            out.append(f"Ask who owned the vehicle or the property. {rule['public_note']} A lawyer must read a yes.")
    if not facts["where"].said and len(states) == 1:
        out.append(f"Confirm the state. {OPTIONS['where'][states[0]]} comes from the form, not from the caller.")
    if not facts["lawyer"].said:
        out.append("Confirm that no lawyer is on the case.")
    if not facts["hurt"].said:
        out.append("Ask what was hurt. The caller names no injury.")
    if not facts["born"].said:
        out.append("Ask for the injured person's date of birth. An adult is assumed.")
    return out


def _why(verdict: str, call: Call, facts: dict, tries: list, ask: str | None, as_of: date) -> str:
    said = REASONS[call.reason]
    if verdict == "ask":
        ends = {e.outcome for _, _, e in tries}
        parts = _branches(tries, facts, as_of)
        if ask == "when" and len(parts) == 2 and not parts[0]["given"]:
            live, dead = sorted(parts, key=lambda b: b["outcome"] == "declined")
            alive, over = (nice_span(*(date.fromisoformat(b[k]) for k in ("from", "to"))) for b in (live, dead))
            return f"The caller's words leave it open. {alive} is still in time. {over} is not."
        if "declined" in ends and len(ends) > 1:
            return "The caller's words fit both a live case and a dead one. One question settles it."
        return "On what we have the turn-down looks right, but it rests on something the caller never said."
    ends = [e for _, _, e in tries]
    if verdict == "declined":
        code, gone = ends[0].code, {e.deadline for e in ends}
        over = f" That ended on {nice(ends[0].deadline)}." if ends[0].deadline and len(gone) == 1 else ""
        if code == call.reason:
            return f"Intake's reason holds. {ends[0].text}{over}"
        return f"Intake's reason was \"{said}\". The turn-down is right, but for another reason. {ends[0].text}{over}"
    if verdict == "lawyer":
        return next(e for e in ends if e.outcome == "lawyer").text
    first = min((e for e in ends if e.outcome == "callback"), key=lambda e: e.deadline)
    if call.reason == "too_old":
        return f"It is not too old. {first.text}"
    if call.reason == "at_fault":
        rule = next((RULES[s] for s in facts["where"].values if s in RULES), None)
        share = next((v for v in facts["fault"].values if isinstance(v, int) and v), None)
        if rule and not rule["fault_bar"]:
            return (f"Shared blame lowers the payment in {rule['name']}. It does not end the case ({rule['fault_cite']}). "
                    f"{first.text}")
        if rule:
            told = f"{share} percent" if share else "Shared blame"
            limit = f"{rule['fault_bar']} percent" if rule["fault_bar"] == 50 else "more than half"
            return f"{told} does not end the case in {rule['name']}. The bar is {limit} ({rule['fault_cite']}). {first.text}"
    if call.reason == "has_lawyer":
        return ("The caller had a lawyer but has none now. " if facts["lawyer"].said else "No lawyer has the case. ") + first.text
    if call.reason == "no_injury":
        return f"The caller does name an injury. {first.text}"
    return first.text


def judge(call: Call, found: list[Found], answers: dict, as_of: date, policy: str = "ask") -> dict:
    facts = gather(call, found, answers)
    tries = _try_all(facts, call, as_of)
    ends = {e.outcome for _, _, e in tries}
    ask = None
    if ends == {"declined"}:
        verdict = "declined"
        for name in ("where", "born"):
            f = facts[name]
            if not f.said:
                other = _try_all(facts | {name: Fact(f.others, False)}, call, as_of)
                if any(e.outcome != "declined" for _, _, e in other):
                    verdict, ask = "ask", name
                    break
    elif "declined" in ends:
        verdict = "ask"
        ask = next((n for n in ("lawyer", "hurt", "fault", "kind", "where", "when", "born", "owner")
                    if _is_open(facts, n) and _matters(tries, n)), "when")
    else:
        verdict = "callback" if "callback" in ends else "lawyer"
    shown_ask = ask
    if verdict == "ask" and policy == "trust":
        verdict, shown_ask = "declined", None
    live = [e for _, _, e in tries if e.outcome == "callback"]
    due = min((e.deadline for e in live), default=as_of if verdict == "ask" else None)
    if verdict in ("declined", "lawyer") or (verdict == "ask" and not facts["when"].said):
        due = as_of if verdict == "ask" else None
    due_now = verdict in ("callback", "ask") and any(e.due_now for e in live)
    return {
        "id": call.id, "verdict": verdict, "why": _why("ask" if verdict == "ask" else verdict, call, facts, tries, ask, as_of),
        "due": due.isoformat() if due else None, "due_now": due_now,
        "days_left": (due - as_of).days if due else None,
        "ask": {"field": shown_ask, "question": QUESTIONS[shown_ask], "options": OPTIONS.get(shown_ask)} if shown_ask else None,
        "branches": _branches(tries, facts, as_of)[:8],
        "also_ask": _also_ask(facts, call, as_of) if verdict in ("callback", "ask") else [],
        "answers": {k: str(v) for k, v in answers.items()},
    }
