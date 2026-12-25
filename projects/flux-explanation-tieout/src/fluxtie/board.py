"""The state of every account, worked out from the ledger, the drafts, the answers and the signatures each time."""
import hashlib
import json

from .checks import ERRORS, check, needs_answer
from .ledger import Line


def must_explain(books, account, threshold):
    """A large change, or large movements that cancel out."""
    if abs(books.change(books.accounts[account])) >= threshold:
        return "change"
    moves = [books.change(rows) for rows in books.parties(account).values()]
    return "netting" if max(moves) >= threshold and min(moves) <= -threshold else None


def correction(books, account, result):
    """The entry that repairs the first error found, as expense lines plus the other side for the reader."""
    for d in result["drivers"]:
        if d["kind"] not in ERRORS or not d["party"]:
            continue
        rows = books.parties(account)[d["party"]]
        if d["kind"] == "moved":
            proof = books.moved(account, d["party"])
            wrong = [x for x in proof if x.month == books.current]
            home = next((x.account for x in proof if x.month == books.prior), None)
            if not wrong or not home:
                continue
            amount, bad = sum(x.cents for x in wrong), wrong[0]
            lines = [_line(bad, bad.account, -amount, "out"), _line(bad, home, amount, "in")]
            return {"why": f"Move {d['party']} from {bad.account} back to {home}.", "lines": lines,
                    "debit": home, "credit": bad.account, "cents": amount}
        proof = books.duplicate(rows) if d["kind"] == "duplicate" else books.unreversed(rows)
        if not proof:
            continue
        # A bill posted three times needs two entries: skip the postings that are already taken out.
        done = sum(x.month == books.current and x.ref == proof[0].ref and x.cents == -proof[0].cents for x in rows)
        bad = proof[1 + done] if d["kind"] == "duplicate" else proof[0]
        other = "2000 Accounts payable" if d["kind"] == "duplicate" else "2100 Accrued liabilities"
        why = f"Take out the extra posting of bill {bad.ref}." if d["kind"] == "duplicate" else \
              f"Reverse last month's accrual for {bad.counterparty}."
        return {"why": why, "lines": [_line(bad, account, -bad.cents, "1", books.current)], "debit": other,
                "credit": account, "cents": bad.cents}
    return None


def _line(bad, account, amount, part, month=None):
    day = f"{month}-28" if month else bad.date
    return Line(f"FIX-{bad.id}-{part}", day, account, bad.counterparty, "CORRECTION", bad.ref,
                f"Corrects {bad.id}", amount)


def seal(books, account, draft, answers):
    return hashlib.sha256(json.dumps([books.stamp(account), draft, answers], sort_keys=True).encode()).hexdigest()[:20]


def account_state(books, account, draft, answers, signed, allowed, threshold):
    rows = books.accounts[account]
    out = {"account": account, "prior": books.total(rows, books.prior), "current": books.total(rows, books.current),
           "change": books.change(rows), "why_needed": must_explain(books, account, threshold), "result": None,
           "questions": [], "entry": None, "seal": None}
    if not out["why_needed"] and not signed:
        return {**out, "status": "quiet"}
    if draft is None:
        return {**out, "status": "todo"}
    result = check(books, account, draft, allowed, threshold)
    out["result"] = result
    if not result["ok"]:
        return {**out, "status": "reopened" if signed else "refused"}
    out["entry"] = correction(books, account, result)
    if out["entry"]:
        return {**out, "status": "error"}
    for d in result["drivers"]:
        q = needs_answer(books, account, d, threshold)
        if q:
            out["questions"].append({"party": d["party"], "question": q, "answer": answers.get(d["party"], "")})
    if any(not q["answer"].strip() for q in out["questions"]):
        return {**out, "status": "reopened" if signed else "question"}
    out["seal"] = seal(books, account, draft, answers)
    if signed:
        return {**out, "status": "signed" if signed == out["seal"] else "reopened"}
    return {**out, "status": "ready"}
