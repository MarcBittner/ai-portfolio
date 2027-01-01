"""Every sum, comparison and verdict. The model's only part is the fields these functions are given."""

import json
from datetime import date

from .db import DUPLICATE_SQL, bill_facts, work_keys
from .reader import cents, fold

NAMES = {"framing": "framing", "roof": "roof", "plumbing": "plumbing", "wiring": "wiring", "windows": "windows",
         "site": "site costs"}
TEAM = "the payment team lead"


def split(gross: int) -> tuple[int, int]:
    """(kept back, payable now) for an amount of billed work; 10 percent, half a cent rounds up."""
    kept = (gross * 10 + 50) // 100
    return kept, gross - kept


def dollars(amount: int) -> str:
    return f"${amount // 100:,}" if amount % 100 == 0 else f"${amount // 100:,}.{amount % 100:02d}"


def day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}"


def reason(code, text, question, who=TEAM, **extra) -> dict:
    return {"code": code, "text": text, "question": question, "who": who, **extra}


def figure(paper: str, *words: str) -> dict:
    return {"paper": paper, "words": [w for w in words if w]}


def same_work(conn, loan: str, facts: dict) -> list:
    return conn.execute(DUPLICATE_SQL, {
        "loan": loan, "trade": fold(facts["trade"]), "work_from": facts["from"], "work_to": facts["to"],
        "total": sum(c for _, c in facts["lines"]), "lines": work_keys(facts["lines"])}).fetchall()


def duplicate_reason(conn, loan: str, paper: str, reading: dict, facts: dict) -> tuple[dict | None, int]:
    """(reason to hold, cents of this very bill already used). The same bill for the same house with money still
    left on it is a second share of it, not a second payment."""
    used = 0
    for row in same_work(conn, loan, facts):
        new_number = row["number_key"] != fold(facts["number"])
        address = conn.execute("SELECT address FROM loan WHERE id = ?", (loan,)).fetchone()[0]
        other_house = row["loan_id"] != loan or row["place_key"] != fold(address)
        very_same = not new_number and row["place_key"] == fold(facts["place"])
        total = sum(c for _, c in facts["lines"])
        if very_same and row["used_cents"] < total:
            used += row["used_cents"]
            continue
        where = " for the builder's other house" if other_house else " for this house"
        n = len(facts["lines"])
        if new_number:
            text = (f"New number, same work: {n} of {n} lines, both dates and the amount are those of the bill "
                    f"paid on {day(row['paid_on'])}{where}.")
        else:
            text = f"This bill was already paid on {day(row['paid_on'])}{where}."
        return reason(
            "paid_before", text,
            f"Which house was this work done in, and is there a separate bill for {address}?",
            f"{TEAM}, who asks {facts['trade']}",
            compare=compare(conn, row["id"], paper, reading)), row["used_cents"]
    return None, used


def compare(conn, paid_id: int, paper: str, reading: dict) -> dict:
    """The words of both bills that say the same thing, and the words that do not."""
    row = conn.execute("SELECT paper, reading, number, loan_id FROM paid_bill WHERE id = ?", (paid_id,)).fetchone()
    old = json.loads(row["reading"])
    if not old:
        return {"paid_bill": paid_id, "paper": paper}
    sides = []
    for r, other in ((reading, old), (old, reading)):
        same = [r["tradesperson"]["words"], r["work_from"]["words"], r["work_to"]["words"], r["total"]["words"]]
        same += [part for line in r["lines"] for part in (line["work"], line["words"])]
        differs = [r[f]["words"] for f in ("number", "place_of_work") if fold(r[f]["value"]) != fold(other[f]["value"])]
        sides.append({"same": same, "differs": differs})
    return {"paid_bill": paid_id, "paper": paper, "left": sides[0], "right": sides[1]}


def check(conn, loan: str, readings: dict) -> dict:
    """`readings` maps paper id to Reading. Lines released earlier on this loan are left out of the sums."""
    unread = [pid for pid, r in readings.items() if r.fields is None]
    request = readings["request"].fields
    if request is None:
        return {"lines": [], "asked": 0, "payable": 0, "unread": unread}
    note = readings["inspection"].fields
    waiver = readings["waiver"].fields
    address = conn.execute("SELECT address FROM loan WHERE id = ?", (loan,)).fetchone()[0]
    released = {}
    for row in conn.execute('SELECT version, lines FROM "release" WHERE loan_id = ?', (loan,)):
        released |= dict.fromkeys(json.loads(row["lines"]), row["version"])
    bills = {fold(r.fields["number"]["value"]): (pid, r.fields) for pid, r in readings.items()
             if pid.startswith("bill-") and r.fields and r.fields["is_bill"]}
    taken: dict[str, int] = {}
    rows = []
    for asked_line in request["lines"]:
        name, gross = asked_line["budget_line"], cents(asked_line["amount"])
        kept, payable = split(gross)
        row = {"line": name, "name": NAMES[name], "asked_gross": gross, "kept": kept, "payable": payable,
               "reasons": [], "asked": figure("request", asked_line["words"]), "bill_says": None,
               "bill_says_cents": None, "bill": None, "seen": "no word", "seen_at": None, "bills": []}
        rows.append(row)
        if name in released:
            row["verdict"] = "released"
            row["released_in"] = released[name]
            continue
        _check_line(conn, loan, address, readings, note, waiver, bills, taken, request, asked_line, row)
        row["verdict"] = "hold" if row["reasons"] else "pay"
    open_rows = [r for r in rows if r["verdict"] != "released"]
    return {
        "lines": rows, "unread": unread, "asked": sum(r["payable"] for r in rows),
        "asked_open": sum(r["payable"] for r in open_rows),
        "payable": sum(r["payable"] for r in rows if r["verdict"] == "pay"),
    }


def _check_line(conn, loan, address, readings, note, waiver, bills, taken, request, asked_line, row):
    name, gross, out = row["line"], row["asked_gross"], row["reasons"]
    found, covered, says = [], 0, 0
    for number in asked_line["bill_numbers"]:
        number = number.removeprefix("bill ").strip()
        if fold(number) in bills:
            found.append(bills[fold(number)])
            continue
        # The paper filed for this line is not the bill the request names.
        pid = f"bill-{name}"
        filed = readings.get(pid)
        if filed and filed.fields and not filed.fields["is_bill"]:
            out.append(reason("not_a_bill", f"A letter is no bill, so there is nothing to pay against. The request "
                              f"still names bill {number}.",
                              f"Which house was this work done in, and is there a separate bill for {address}?"))
            row["bill"] = figure(pid)
        elif filed and filed.fields is None:
            out.append(reason("unreadable", "The bill could not be read with certainty.",
                              "What are the number, the lines and the total on this bill?"))
            row["bill"] = figure(pid)
        else:
            # A new number on the bill: it is still the paper filed for this line.
            if filed and filed.fields:
                found.append((pid, filed.fields))
                continue
            out.append(reason("no_bill", f"Bill {number} is not among the papers.", "Can the builder send it?"))
    for pid, bill in found:
        facts = bill_facts(bill)
        total = sum(c for _, c in facts["lines"])
        says += total
        row["bills"].append(pid)
        row["bill"] = row["bill"] or figure(pid, bill["total"]["words"])
        double, used = duplicate_reason(conn, loan, pid, bill, facts)
        if double:
            out.append(double)
        share = max(0, min(gross - covered, total - used - taken.get(pid, 0)))
        taken[pid] = taken.get(pid, 0) + share
        covered += share
        if fold(facts["place"]) != fold(address):
            out.append(reason("other_address", f"The bill names another address: {facts['place']}.",
                              f"Was this work done at {address}?", figure=figure(pid, bill["place_of_work"]["words"])))
        _check_waiver(waiver, pid, bill, facts, total, out)
    if found:
        row["bill_says_cents"] = says
    # Work already paid leaves nothing on the bill; saying so twice would only bury the reason that matters.
    if found and covered < gross and not any(r["code"] == "paid_before" for r in out):
        out.append(reason("bills_short", f"The bills leave {dollars(covered)} for this line, less than the "
                          f"{dollars(gross)} of work asked for. Each dollar of a bill is counted once.",
                          f"Which bill covers the other {dollars(gross - covered)}?"))
    _check_seen(note, name, [bill_facts(b) for _, b in found], out, row)
    _check_budget(conn, loan, request, name, gross, asked_line, out)


def _check_waiver(waiver, pid, bill, facts, total, out):
    if waiver is None:
        out.append(reason("unreadable", "The lien waiver could not be read with certainty.",
                          "What amount and last day of work does the waiver name?"))
        return
    if fold(waiver["tradesperson"]["value"]) != fold(facts["trade"]):
        return
    amount, through = cents(waiver["amount"]["value"]), waiver["through_date"]["value"]
    short = []
    if amount < total:
        short.append((f"{dollars(amount)}, the bill is {dollars(total)}", waiver["amount"]["words"]))
    if through < facts["to"]:
        short.append((f"work through {day(through)}, the bill runs to {day(facts['to'])}",
                      waiver["through_date"]["words"]))
    if short:
        out.append(reason(
            "waiver", "The waiver does not cover the bill: it names " + " and ".join(s for s, _ in short) + ".",
            "Can the tradesperson sign a waiver that covers the whole bill?",
            figure=figure("waiver", *(w for _, w in short))))


def _check_seen(note, name, bills, out, row):
    if note is None:
        out.append(reason("unreadable", "The inspector's note could not be read with certainty.",
                          "Did the inspector see this work?", "the inspector"))
        return
    items = [i for i in note["items"] if i["budget_line"] == name]
    row["seen_at"] = figure("inspection", *(i["words"] for i in items), note["visit_date"]["words"])
    if not items:
        out.append(reason("not_seen", "The inspector's note says nothing about this work.",
                          "Did you see this work?", "the inspector"))
        return
    if any(i["finding"] == "not_done" for i in items):
        row["seen"] = "not done"
        out.append(reason("not_seen", "The inspector did not see this work.", "Is the work there now?",
                          "the inspector"))
        return
    visit = note["visit_date"]["value"]
    row["seen"] = f"done, {day(visit)}"
    late = [b for b in bills if b["to"] > visit]
    if late:
        out.append(reason("not_seen", f"The inspector came on {day(visit)}, before the day the bill says the work "
                          f"was done ({day(late[0]['to'])}).", "Can the inspector look again?", "the inspector"))


def _check_budget(conn, loan, request, name, gross, asked_line, out):
    budget, paid = conn.execute("SELECT budget_cents, paid_before_cents FROM budget WHERE loan_id = ? AND line = ?",
                                (loan, name)).fetchone()
    signed = conn.execute("SELECT from_line, to_line, cents FROM signed_change WHERE loan_id = ?", (loan,)).fetchall()
    moved = sum(c if b == name else -c for a, b, c in signed if name in (a, b))
    released = conn.execute(
        "SELECT coalesce(sum(u.cents), 0) FROM paid_use u JOIN paid_bill p ON p.id = u.bill_id "
        "WHERE u.loan_id = ? AND u.budget_line = ? AND p.by_release = 1", (loan, name)).fetchone()[0]
    left = budget + moved - paid - released
    unsigned = [m for m in request["money_moved"] if m["to_line"] == name and not any(
        a == m["from_line"] and b == name and c == cents(m["amount"]) for a, b, c in signed)]
    for move in unsigned:
        out.append(reason(
            "moved_no_yes", f"The request moves {dollars(cents(move['amount']))} from {NAMES[move['from_line']]} to "
            f"this line. The lender has not signed a yes.", "Does the lender agree to move this money?",
            "the loan officer", figure=figure("request", move["words"])))
    if gross > left:
        out.append(reason("over_budget", f"{dollars(gross)} is asked, but only {dollars(left)} is left in this line.",
                          "Where is the difference to come from?", "the loan officer"))
