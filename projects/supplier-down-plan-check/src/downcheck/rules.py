"""What stops, whether the plan holds, what a decision changes and when the supervisor must be told."""
from datetime import date, datetime, timedelta

from .papers import Book, Figure, firm_key

TONIGHT = date(2027, 1, 15)
YEAR = timedelta(days=365)
OFFICER = "Information Security Officer"


class RuleError(ValueError):
    pass


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


def hours(h: float | None) -> str:
    return "not known" if h is None else f"{h:g} h"


def current(paper) -> bool:
    return paper is not None and TONIGHT - paper.dated <= YEAR


def _state(paper, what: str) -> str:
    return f"No {what} on file" if paper is None else f"Out of date: dated {day(paper.dated)}"


def firms(book: Book, name: str) -> dict:
    listed = book.lists.get(name)
    return {firm_key(f): (f, line) for f, line in listed.firms} if current(listed) else {}


def _proof(line, note: str = "") -> dict:
    return {"paper": line.paper, "owner": line.owner, "line": line.number, "text": line.text, "note": note}


def _dated_proof(figure: Figure) -> dict:
    return _proof(figure.line, f"Dated {day(figure.dated)}" + ("" if current(figure) else ", out of date, not counted"))


def down_with(book: Book, failed: str) -> list[dict]:
    """Suppliers whose own list names a data center firm that the failed supplier's list names too."""
    mine = firms(book, failed)
    out = []
    for other in book.suppliers:
        shared = [k for k in firms(book, other) if k in mine]
        if other != failed and shared:
            name, line = mine[shared[0]]
            out.append({"name": other, "firm": name, "proof": [_proof(line), _proof(firms(book, other)[shared[0]][1])]})
    return out


def recovery(book: Book, name: str, down: set[str]) -> dict:
    """Hours until a down supplier's work is back, counting only current test results."""
    supplier, test, claim = book.suppliers[name], book.tests.get(name), book.claims.get(name)
    tested = test.hours if current(test) else None
    counted, notes = tested, []
    proof = [_proof(supplier["line"])]
    if claim:
        proof.append(_dated_proof(claim))
    proof.append(
        _dated_proof(test)
        if test
        else {"paper": "Recovery test report", "owner": name, "line": None, "text": "", "note": "No test report on file"}
    )
    second = supplier["second"]
    if second:
        shared = set(firms(book, second)) & set(firms(book, name))
        switch = book.tests.get(second)
        if second in down or shared:
            notes.append(f"The plan's second supplier, {second}, fails too.")
        elif not firms(book, second):
            notes.append(f"Whether {second} shares a data center is not known, so it is not counted.")
        elif current(switch):
            proof.append(_dated_proof(switch))
            counted = switch.hours if counted is None else min(counted, switch.hours)
            notes.append(f"The second supplier, {second}, took over in {hours(switch.hours)} in its last switch test.")
    return {"plan": supplier["plan"], "tested": tested, "counted": counted, "proof": proof, "notes": notes}


def stop_times(book: Book, down: set[str]) -> list[dict]:
    by_name = {s["name"]: s for s in book.services}
    seen: dict[str, tuple[float | None, set[str]]] = {}

    def visit(name: str) -> tuple[float | None, set[str]]:
        if name not in seen:
            stops, roots = [], set()
            for need, buffer in by_name[name]["needs"]:
                if need in by_name:
                    at, upstream = visit(need)
                else:
                    at, upstream = (0, {need}) if need in down else (None, set())
                if at is not None:
                    stops.append(at + buffer)
                    roots |= upstream
            seen[name] = (min(stops) if stops else None, roots)
        return seen[name]

    out = []
    for s in book.services:
        at, roots = visit(s["name"])
        if at is not None:
            out.append({"name": s["name"], "limit": s["limit"], "stops": at, "roots": sorted(roots)})
    return sorted(out, key=lambda s: (s["stops"], s["limit"], s["name"]))


def _worst(values: list) -> float | None:
    return None if None in values else max(values)


def scenario(book: Book, failed: str) -> dict:
    if failed not in book.suppliers:
        raise RuleError("Choose one of the eight suppliers.")
    also = down_with(book, failed)
    down = {failed, *(a["name"] for a in also)}
    found = {name: recovery(book, name, down) for name in down}
    services = stop_times(book, down)
    for s in services:
        parts = [found[r] for r in s["roots"]]
        s["plan"], s["tested"], s["counted"] = (_worst([p[k] for p in parts]) for k in ("plan", "tested", "counted"))
        s["without"] = None if s["counted"] is None else max(0, s["counted"] - s["stops"])
        s["ok"] = s["without"] is not None and s["without"] <= s["limit"]
        s["proof"] = [line for p in parts for line in p["proof"]]
        s["notes"] = [note for p in parts for note in p["notes"]]
        s["culprits"] = [
            r for r in s["roots"] if found[r]["counted"] is None or found[r]["counted"] - s["stops"] > s["limit"]
        ]

    bad = [s for s in services if not s["ok"]]
    listed = book.lists.get(failed)
    at, weak, why = None, None, "Every service is back within the time customers can be without it."
    if bad:
        at, weak = bad[0]["name"], bad[0]["culprits"][0]
        if bad[0]["counted"] is None:
            why = f"No current test shows how long {weak} needs, so the recovery time is not known."
        else:
            why = (
                f"The last test took {hours(bad[0]['counted'])}. Customers would be without it for "
                f"{hours(bad[0]['without'])}; the limit is {hours(bad[0]['limit'])}."
            )
    elif not current(listed):
        at, weak = services[0]["name"], failed
        why = (
            f"{_state(listed, 'list of subcontractors')} for {failed}, "
            "so what else fails with it is not known."
        )
    unchecked = [n for n in book.suppliers if n != failed and not current(book.lists.get(n))]
    if at is None and unchecked:
        why += f" Not checked for a shared data center, so not known: {', '.join(unchecked)}."
    return {
        "supplier": failed,
        "also": also,
        "services": services,
        "holds": at is None,
        "at": at,
        "why": why,
        "weak": weak,
        "unchecked": [
            f"{n} ({'no list' if n not in book.lists else f'list dated {day(book.lists[n].dated)}, out of date'})"
            for n in unchecked
        ],
        "candidates": book.candidates.get(weak, []),
    }


def _date_ahead(text: str | None) -> date:
    try:
        d = date.fromisoformat(text or "")
    except ValueError:
        raise RuleError("Give a date.") from None
    if d <= TONIGHT:
        raise RuleError(f"The date must be after today, {day(TONIGHT)}.")
    if d - TONIGHT > YEAR:
        raise RuleError("The date must be within 12 months.")
    return d


def decide(book: Book, result: dict, decision: dict) -> dict:
    if result["holds"]:
        raise RuleError("The plan holds here, so there is nothing to decide.")
    weak = result["weak"]
    owner = book.suppliers[weak]["owner"]
    kind = decision.get("kind")
    if kind == "accept":
        until = _date_ahead(decision.get("until"))
        reason = " ".join((decision.get("reason") or "").split())
        if not reason:
            raise RuleError("Write a short reason for accepting the risk.")
        return {
            "status": f"Accepted until {day(until)}",
            "changed": [
                f"Risk accepted until {day(until)}. Reason given: {reason}",
                "Accepting fixes nothing. The plan still does not hold.",
            ],
            "open": [{"item": "Sign the acceptance, and review it before it ends", "owner": "Chief Risk Officer"}],
        }
    if kind == "test":
        until = _date_ahead(decision.get("until"))
        return {
            "status": f"New test due {day(until)}",
            "changed": [
                f"A new recovery test is demanded from {weak}, result due {day(until)}.",
                "Until it arrives, today's papers still count.",
            ],
            "open": [{"item": f"Collect the test report from {weak} by {day(until)}", "owner": owner}],
        }
    if kind == "second":
        name = decision.get("candidate")
        if name not in book.candidates.get(weak, []):
            raise RuleError(f"That firm is not listed as a second supplier for {weak}.")
        listed = book.lists.get(name)
        if not current(listed):
            raise RuleError(
                f"{name} is refused: {_state(listed, 'list of subcontractors').lower()}, "
                "so whether it would fail at the same time is not known."
            )
        for other in [weak, result["supplier"], *(a["name"] for a in result["also"])]:
            shared = [k for k in firms(book, name) if k in firms(book, other)]
            if shared:
                firm = firms(book, other)[shared[0]][0]
                raise RuleError(f"{name} is refused: it uses {firm}, the same data center firm as {other}.")
        own = ", ".join(f for f, _ in listed.firms)
        return {
            "status": "Switch test not run",
            "changed": [
                f"{name} is to be prepared as second supplier for {weak}.",
                f"Its list names {own}, which the failed suppliers' lists do not.",
                "No switch has been tested, so the recovery time is still not proven.",
            ],
            "open": [{"item": f"Contract {name} and run a switch test", "owner": owner}],
        }
    raise RuleError("Choose one of the three decisions.")


def clock(determined: dict | None) -> dict:
    if not determined or determined.get("answer") != "yes":
        return {
            "deadline": None,
            "text": "No deadline yet. The 36 hours start when the bank determines that a notification incident "
            "has occurred (the rule's name for a serious computer incident). A person decides that, not this page.",
        }
    try:
        when = datetime.fromisoformat(determined.get("at") or "")
    except ValueError:
        raise RuleError("Give the date and time of the determination.") from None
    if when.tzinfo or not TONIGHT <= when.date() <= TONIGHT + timedelta(days=90):
        raise RuleError("Give a local time from tonight to 90 days ahead.")
    end = when + timedelta(hours=36)
    deadline = f"{end:%A} {day(end.date())}, {end:%H:%M}"
    return {
        "deadline": deadline,
        "text": f"Tell the supervisor (the FDIC) as soon as possible and no later than {deadline}.",
    }


def report(book: Book, result: dict, told: dict, decision: dict | None) -> dict:
    todo = []
    for s in result["services"]:
        if not s["ok"]:
            gap = (
                "recovery time not known"
                if s["without"] is None
                else f"customers without it {hours(s['without'])}, limit {hours(s['limit'])}"
            )
            todo.append({"item": f"{s['name']}: {gap}", "owner": book.suppliers[s["culprits"][0]]["owner"]})
    for a in result["also"]:
        todo.append(
            {
                "item": f"{result['supplier']} and {a['name']} both depend on {a['firm']}",
                "owner": book.suppliers[result["supplier"]]["owner"],
            }
        )
    if not current(book.lists.get(result["supplier"])):
        todo.append(
            {
                "item": f"Get a current list of subcontractors from {result['supplier']}",
                "owner": book.suppliers[result["supplier"]]["owner"],
            }
        )
    if not told["deadline"]:
        todo.append({"item": "Decide whether this is a notification incident", "owner": OFFICER})
    if decision:
        if decision["status"].startswith("Accepted"):
            todo = [{**t, "item": f"{t['item']} (risk {decision['status'][0].lower()}{decision['status'][1:]}, not fixed)"} for t in todo]
        todo += decision["open"]
    verdict = "The plan holds." if result["holds"] else f"The plan does not hold, at {result['at']}."
    return {
        "title": f"If {result['supplier']} fails on {day(TONIGHT)}",
        "to": "Chief Risk Officer",
        "by": OFFICER,
        "result": f"{verdict} {result['why']}",
        "stops": [s["name"] for s in result["services"]],
        "clock": told["text"],
        "decision": decision["status"] if decision else "Not taken yet",
        "changed": decision["changed"] if decision else ["No decision taken yet."],
        "open": todo or [{"item": "Nothing open from this run", "owner": OFFICER}],
    }


def run(book: Book, request: dict) -> dict:
    result = scenario(book, request.get("supplier"))
    told = clock(request.get("determined"))
    decision = decide(book, result, request["decision"]) if request.get("decision") else None
    result["clock"] = told
    result["decision"] = decision
    result["report"] = report(book, result, told, decision)
    return result
