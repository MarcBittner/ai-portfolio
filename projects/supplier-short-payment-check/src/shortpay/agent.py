"""Gathers the three sources for one mail, has the rule decide, and writes the ledger."""

from dataclasses import dataclass, field

from . import mail, sheet
from .orders import OrderSystemError
from .rules import Decision, Fact, decide
from .text import day, money, norm_part


@dataclass
class Session:
    facts: dict = field(default_factory=dict)
    ledger: list = field(default_factory=list)


def _person(reason, text):
    return Decision("person", 0, reason, None), text


def check(session, text, limit, client):
    fields, read_by = mail.read(text)
    record, question_text, rows, decision, written_before = None, None, [], None, False
    if fields.invoice is None:
        decision, question_text = _person(
            "The mail names no invoice.",
            "Which invoice is this about? Add its number to the mail and press Check this claim.")
    else:
        try:
            record = client.invoice(fields.invoice)
        except OrderSystemError:
            decision, question_text = _person(
                "The order system did not answer.", "Is the order system running? Press Check this claim again.")
        else:
            if record is None:
                decision, question_text = _person(
                    f"The order system has no invoice {fields.invoice}.",
                    f"Is invoice {fields.invoice} one of ours? Correct the number in the mail if not.")
    if record:
        rows = [r for r in sheet.read_sheet() if r.po == record["order"]["po"]]
        arrivals = arrived(rows)
        number = record["invoice"]["no"]
        mine = [x for x in session.ledger if x["invoice"] == number]
        earlier = next((x for x in mine if x["mail"] == mail.digest(text)), None)
        if earlier:
            written_before = True
            decision = Decision("pay", earlier["cents"], earlier["reason"])
        else:
            paid = sum(p["cents"] for p in record["payments"]) + sum(x["cents"] for x in mine)
            decision = decide(record["invoice"], record["order"], paid, arrivals, limit, session.facts)
            if mine and decision.verdict == "refuse":
                line = mine[-1]
                who = f", after {line['by']} answered" if line["by"] else ""
                decision = Decision("refuse", 0, f"{decision.reason} Ledger line {line['n']} already paid "
                                                 f"{money(line['cents'])}{who}. Not asked again.", settled_by=decision.settled_by)
            if decision.verdict == "pay":
                session.ledger.append({
                    "n": len(session.ledger) + 1, "invoice": number, "cents": decision.cents,
                    "mail": mail.digest(text), "reason": decision.reason,
                    "by": ", ".join(dict.fromkeys(f.by for f in decision.settled_by)),
                })
    return result(session, fields, read_by, record, rows, decision, question_text, written_before, client)


def pending(session, text, limit, client):
    """The open question for this mail. Writes nothing."""
    number = mail.read(text)[0].invoice
    record = client.invoice(number) if number else None
    if not record:
        return None
    order = record["order"]
    arrivals = arrived(r for r in sheet.read_sheet() if r.po == order["po"])
    paid = sum(p["cents"] for p in record["payments"])
    paid += sum(x["cents"] for x in session.ledger if x["invoice"] == record["invoice"]["no"])
    return decide(record["invoice"], order, paid, arrivals, limit, session.facts).question


def arrived(rows):
    totals = {}
    for r in rows:
        totals[r.part] = totals.get(r.part, 0) + r.qty
    return totals


def answer(session, question, agreed, by, on, note):
    session.facts[(question.po, question.part, question.kind)] = Fact(agreed, by, on, note)


def result(session, fields, read_by, record, rows, decision, question_text, written_before, client):
    question = decision.question
    if question:
        ask = {"key": question.key, "text": question.text, "yes": question.yes, "no": question.no,
               "kind": question.kind}
    elif question_text:
        ask = {"key": None, "text": question_text}
    else:
        ask = None
    order_lines = []
    if record:
        inv, order = record["invoice"], record["order"]
        order_lines += [f"Order {order['po']}: {x['qty']} x {x['part']} ({x['name']}) at {money(x['cents'])}"
                        for x in order["lines"]]
        order_lines += [f"Invoice {inv['no']} from {inv['supplier']}: {x['qty']} x {x['part']} at "
                        f"{money(x['cents'])}" for x in inv["lines"]]
        order_lines += [f"Paid {money(p['cents'])} on {day(p['on'])}" for p in record["payments"]]
    wanted = {norm_part(x["part"]): x["part"] for x in record["invoice"]["lines"]} if record else {}
    return {
        "verdict": decision.verdict,
        "amount": money(decision.cents) if decision.verdict == "pay" else None,
        "reason": decision.reason,
        "question": ask,
        "written_before": written_before,
        "mail": {**mail.as_dict(fields), "read_by": read_by},
        "sheet": [r.line(wanted[r.part]) for r in rows if r.part in wanted],
        "order": order_lines,
        "calls": [c.status for c in client.calls],
        "ledger": ledger_view(session),
    }


def ledger_view(session):
    return [{"n": x["n"], "invoice": x["invoice"], "amount": money(x["cents"]), "by": x["by"]}
            for x in session.ledger]
