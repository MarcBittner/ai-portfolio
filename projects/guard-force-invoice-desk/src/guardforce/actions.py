"""The manager's decisions. Each one changes the case, and the whole review runs again on it."""
import copy
import csv
import io

from .engine import review
from .explain import TITLES
from .tables import COLUMNS, parse_date, parse_time, read_case, read_table, stamp

NEEDS = {"proof": {"unproven", "not_worked"}, "no_proof": {"unproven"}, "credential": {"unqualified"},
         "approve": {"overtime", "not_ordered", "over_headcount"}}


class Refused(Exception):
    pass


def append(case: dict, name: str, row: dict) -> None:
    """Rewrites the table with one more row; the reader's own column order may differ from ours."""
    rows = [r for _, r in read_table(name, case["tables"].get(name) or ",".join(COLUMNS[name]))]
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS[name], lineterminator="\n")
    w.writeheader()
    w.writerows([*rows, row])
    case["tables"][name] = out.getvalue()


def act(raw: dict, action: dict) -> dict:
    parsed = read_case(raw)
    before = review(parsed)
    kind, line = str(action.get("kind", "")), str(action.get("line", ""))
    reference = str(action.get("reference") or "").strip()[:80]
    if kind not in {*NEEDS, "pay_anyway"}:
        raise Refused(f"Unknown decision '{kind}'.")
    if not reference:
        raise Refused("Write down what this rests on: a sheet, a ticket or who said so.")
    on_line = [f for f in before["findings"] if f["line"] == line]
    wanted = NEEDS.get(kind) or {str(action.get("reason"))} - {"unproven"}
    found = [f for f in on_line if f["reason"] in wanted and action.get("reason") in (None, f["reason"])]
    if not found:
        raise Refused(f"Line {line} has nothing open that this decision settles. It may be settled already.")
    finding, ln = found[0], next(x for x in parsed.lines if x.id == line)
    case = copy.deepcopy(raw)
    case.setdefault("rulings", [])
    if kind == "proof":
        a, b = parse_time(str(action.get("from") or "")), parse_time(str(action.get("to") or ""))
        if b <= a:
            raise Refused("The proof must end after it starts.")
        if not any(a < parse_time(y) and b > parse_time(x) for x, y in finding["windows"]):
            raise Refused(f"That proof does not touch the open hours, {finding['when']}.")
        case["rulings"].append({"kind": kind, "line": line, "from": stamp(a), "to": stamp(b), "reference": reference})
    elif kind == "no_proof":
        case["rulings"].append({"kind": kind, "line": line, "reference": reference})
    elif kind == "pay_anyway":
        case["rulings"].append({"kind": kind, "line": line, "reason": finding["reason"], "reference": reference})
    elif kind == "credential":
        name = str(action.get("credential") or finding["missing"][0]).lower()
        if name not in finding["missing"]:
            raise Refused(f"This post is missing {', '.join(finding['missing'])}, not {name}.")
        a, b = parse_date(str(action.get("from") or "")), parse_date(str(action.get("to") or ""))
        append(case, "credentials", {"officer": ln.officer, "credential": name, "valid_from": a.isoformat(),
                                     "valid_to": b.isoformat(), "reference": reference})
    else:
        overtime = finding["reason"] == "overtime"
        a, b = parse_time(finding["windows"][0][0]), parse_time(finding["windows"][-1][1])
        append(case, "approvals", {"ref": reference, "post": ln.post, "from": stamp(a), "to": stamp(b),
                                   "extra_officers": 0 if overtime else 1, "overtime": "yes" if overtime else "no"})
    after = review(read_case(case))
    return {"case": case, "review": after, "change": compare(before, after, finding)}


def compare(before: dict, after: dict, finding: dict) -> dict:
    return {"about": f"Line {finding['line']}: {TITLES[finding['reason']]}",
            "pay_now": after["money"]["pay_now"] - before["money"]["pay_now"],
            "disputed": after["money"]["disputed"] - before["money"]["disputed"],
            "held": after["money"]["held"] - before["money"]["held"],
            "credit": after["money"]["credit"] - before["money"]["credit"],
            "fill": [before["cover"]["fill"], after["cover"]["fill"]],
            "step": [before["step"]["title"], after["step"]["title"]]}
