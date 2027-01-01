"""One check of the three releases, in the words the page shows."""
import json
from collections import Counter
from functools import cache

from . import stuck
from .clients import BY_KEY, CLIENTS, Client
from .logs import Log, load
from .paths import DATA
from .rule import RUNS, Case, Rule, Verdict, agreement, judge
from .sentence import say

ROUTES = {"PAY": "pay it now", "PAPERS": "ask for the missing papers", "LATE": "refuse, reported too late",
          "DESK": "dangerous goods desk", "HANDLER": "send to a claims handler", "ASK": "ask which part is broken"}


def words(client: Client, answer: str) -> str:
    if client.key == "letters":
        return answer
    return ROUTES.get(answer.strip().upper(), answer.strip().upper())


@cache
def person_marks() -> dict:
    return json.loads((DATA / "person_marks.json").read_text())


def grader_marks() -> list[dict]:
    """The grader's marks set against the person's marks on the same 40 letters."""
    marks = person_marks()["marks"]
    out = []
    for name, label in (("facts", "date, time, place and preparation"), ("tone", "tone")):
        grader = [load(m["version"]).marks[m["id"]][name][m["run"] - 1] for m in marks]
        a = agreement([m[name] for m in marks], grader)
        out.append({"name": name, "label": label, "agree": a.agree, "total": a.total, "caught": a.caught,
                    "person_failed": a.person_failed, "used": a.used})
    return out


def _cases(old: Log, new: Log, mark: str) -> list[Case]:
    return [Case(c, old.kinds[c], sum(old.marks[c][mark]), sum(new.marks[c][mark])) for c in old.kinds]


def _number(case_id: str) -> int:
    return int(case_id[1:])


def _usual(log: Log, case: str) -> str:
    return Counter(log.answers[case]).most_common(1)[0][0]


def _count(n: int, one: str = "case", many: str = "cases") -> str:
    return f"{n} {one if n == 1 else many}"


def _cases_that(n: int) -> str:
    return "No case" if n == 0 else _count(n)


def reason(client: Client, rule: Rule, v: Verdict, total: int) -> str:
    rose = v.new_score > v.old_score
    averaged = (f" The total score rose from {v.old_score} to {v.new_score} of 100, "
                "so an average would have let this through.") if rose else ""
    counts = f"{_cases_that(v.worse)} got worse and {v.better or 'none'} got better"
    if v.why == "protected":
        n = len(v.protected_broken)
        return (f"{_count(n)} about {client.names[rule.never]} worked before and {'fails' if n == 1 else 'fail'} now. "
                f"This client allows none.{averaged}")
    if v.why == "too many":
        return (f"{_count(len(v.broken))} that worked before {'fails' if len(v.broken) == 1 else 'fail'} now. "
                f"This client allows {rule.may_break}.{averaged}")
    if v.why == "real fall":
        where = f" among {client.names[v.fell_in]}" if v.fell_in else ""
        return (f"More cases got worse{where} than chance explains, and more than the {rule.may_break} "
                f"this client allows. In all {total} cases: {counts}.{averaged}")
    if v.why == "too few":
        more = f"about {v.needed} are needed" if v.needed else "many more are needed"
        return f"Cannot tell with {total} cases ({counts}); {more}."
    broken = len(v.broken)
    allowed = (f"{_cases_that(broken)} that worked before {'fails' if broken <= 1 else 'fail'} now; "
               f"this client allows {rule.may_break}.")
    if v.new_score < v.old_score:
        often = f"about 1 time in {round(1 / v.p)}" if v.p < 1 else "every time"
        return (f"The score is {v.old_score - v.new_score} points lower, but {counts}. A coin toss splits "
                f"{v.worse + v.better} changes at least this badly {often}, so the lower total is probably chance. "
                f"{allowed}")
    return f"{counts}. {allowed}"


def _shown(client: Client, old: Log, new: Log, case: str, mark: str) -> dict:
    return {
        "case": _number(case), "kind": client.names[old.kinds[case]], "input": old.inputs[case],
        "old": words(client, _usual(old, case)), "new": words(client, _usual(new, case)),
        "client": words(client, old.targets[case]),
        "old_passed": sum(old.marks[case][mark]), "new_passed": sum(new.marks[case][mark]), "runs": RUNS,
    }


def release_for(client: Client, rule: Rule) -> dict:
    old, new = load(client.running), load(client.new)
    grader = grader_marks() if client.key == "letters" else None
    mark = "facts" if grader else "pass"
    cases = _cases(old, new, mark)
    v = judge(cases, rule)
    decision, why, text = v.decision, v.why, reason(client, rule, v, len(cases))
    if grader and not grader[0]["used"]:
        decision, why = "cannot tell", "grader"
        text = "The grader disagrees with the person too often, so its score is not used. A person has to mark these."
    # The case that stopped it; without a stop, the worst change if there is one.
    order = v.protected_broken or v.broken
    shown = _shown(client, old, new, min(order, key=_number), mark) if order else None
    return {
        "key": client.key, "who": client.who, "tool": client.tool, "decision": decision, "why": why, "reason": text,
        "total": len(cases), "old_score": v.old_score, "new_score": v.new_score, "worse": v.worse,
        "better": v.better, "p": round(v.p, 4), "broken": sorted(map(_number, v.broken)), "shown": shown,
        "grader": grader, "rule": {"may_break": rule.may_break, "never": rule.never},
        "kinds": client.names,
    }


def sit_down() -> dict | None:
    for client in CLIENTS:
        found = stuck.stuck_cases(client)
        if not found:
            continue
        case, number = found["case"], _number(found["case"])
        old, new = load(client.running), load(client.new)
        kind = client.names[new.kinds[case]]
        changed = ", ".join(found["changed"][:-1]) + " and " + found["changed"][-1]
        note = (f"Sit down with the {client.tool.lower()} team on case {number}: it has failed in the last "
                f"{found['runs']} test runs. The changes in between edited {changed}; none of these covers {kind}.")
        sentence, writer = say(note, number)
        return {"key": client.key, "case": number, "runs": found["runs"], "more": found["more"],
                "changed": found["changed"], "sentence": sentence, "writer": writer,
                "shown": _shown(client, old, new, case, "pass")}
    return None


def check(rules: dict[str, Rule] | None = None) -> dict:
    rules = rules or {}
    releases = [release_for(c, rules.get(c.key, c.rule)) for c in CLIENTS]
    releases.sort(key=lambda r: {"stop": 0, "cannot tell": 1, "release": 2}[r["decision"]])
    return {"releases": releases, "stuck": sit_down()}


def valid_rule(key: str, may_break: int, never: str | None) -> Rule:
    client = BY_KEY[key]
    if never is not None and never not in client.names:
        raise ValueError("That kind of case does not exist for this client.")
    return Rule(may_break=may_break, never=never)
