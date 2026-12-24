"""What the desk tells the reader. Every figure comes from files the COBOL programs wrote in this very request."""
import difflib
from datetime import date
from pathlib import Path

from . import job
from .copybook import cells, parse
from .night import ACCOUNTS, DATE, RECORD, Night, Payment, accounts_file, balances, pack

COBOL = Path(__file__).parent / "cobol"
if not COBOL.exists():
    COBOL = Path(__file__).parents[2] / "cobol"
JOURNAL_RECORD = 46
CHECKPOINT_RECORD = 46
MAX_BYTES = 20_000


class Refused(Exception):
    """The request makes sense but cannot be done in this state."""


def dollars(cents: int) -> str:
    return f"{'-' if cents < 0 else ''}{abs(cents) // 100:,}.{abs(cents) % 100:02}"


def _many(n: int, one: str) -> str:
    return f"{n} {one}{'' if n == 1 else 's'}"


def _journal(data: bytes) -> set[int]:
    return {int(data[at:at + 6]) for at in range(0, len(data), JOURNAL_RECORD)}


def _checkpoint(data: bytes) -> int:
    return int(data[-CHECKPOINT_RECORD:][:6]) if data else 0


def _first_run(f: job.Folder, night: Night, every: int) -> job.Step:
    f.load_accounts(accounts_file())
    f.write("PAYFILE", night.file())
    return f.post("released", restart=False, every=every)


def _stopped_at(night: Night, f: job.Folder) -> Payment | None:
    """The runtime names the field, not the record. It is the first one after the last checkpoint whose amount is not packed."""
    done = _checkpoint(f.read("CHECKPT"))
    return next((p for p in night.payments if p.no > done and p.cents is None), None)


def source(release: str) -> list[str]:
    return (COBOL / release / "PAYPOST.cbl").read_text().splitlines()


def _step(step: job.Step) -> dict:
    says = "stopped" if step.abend_line else " ".join(step.sysout[-1].removeprefix("PAYPOST").split()).capitalize() if step.sysout else ""
    return {"program": step.program, "code": None if step.abend_line else step.code, "sysout": step.sysout, "says": says,
            "abend": f"PAYPOST.cbl line {step.abend_line}: {step.abend}" if step.abend_line else ""}


def tonight(night: Night, every: int) -> dict:
    with job.folder() as f:
        step = _first_run(f, night, every)
        posted = _journal(f.read("JOURNAL"))
        done = _checkpoint(f.read("CHECKPT"))
        out = {"payments": len(night.payments), "every": every, "run": _step(step), "stopped": step.abend_line is not None,
               "checkpoint": done, "posted": len(posted), "after_checkpoint": sorted(n for n in posted if n > done), "record": None}
        if step.abend_line:
            bad = _stopped_at(night, f)
            if bad is None:
                raise RuntimeError("the job stopped and no bad amount was found")
            layout = parse((COBOL / "copybooks" / "PAYREC.cpy").read_text())[0]
            lines = source("released")
            at = step.abend_line - 1
            out |= {"record": bad.no, "account": bad.account, "cells": [vars(c) for c in cells(layout, bad.record())],
                    "source": [{"no": i + 1, "text": lines[i], "here": i == at} for i in range(max(0, at - 4), min(len(lines), at + 3))],
                    "also_bad": [p.no for p in night.payments if p.cents is None and p.no != bad.no]}
        return out


def _proof(night: Night, after: dict[str, int], kept: set[int], second: set[int]) -> dict:
    """Balances as they should be, counted from the payment file alone, against the balances in the account file."""
    opening = {f"{no:06}": (name, cents) for no, name, cents in ACCOUNTS}
    valid = [p for p in night.payments if p.cents is not None and p.account in opening]
    rows = []
    for account, (name, cents) in opening.items():
        should = cents - sum(p.cents for p in valid if p.account == account)
        if after[account] != should:
            rows.append({"account": account, "name": name, "opening": dollars(cents), "should": dollars(should), "is": dollars(after[account]),
                         "off": dollars(after[account] - should),
                         "twice": [p.no for p in valid if p.account == account and p.no in kept & second],
                         "never": [p.no for p in valid if p.account == account and p.no not in kept | second]})
    twice = [p for p in valid if p.no in kept & second]
    never = [p for p in valid if p.no not in kept | second]
    return {"wrong": rows, "accounts": len(opening), "twice": len(twice), "twice_total": dollars(sum(p.cents for p in twice)),
            "never": len(never), "never_total": dollars(sum(p.cents for p in never))}


def restart(night: Night, every: int, program: str, start: str, accounts: str) -> dict:
    with job.folder() as f:
        first = _first_run(f, night, every)
        if not first.abend_line:
            raise Refused("The job did not stop on this file, so there is nothing to restart.")
        kept, done = _journal(f.read("JOURNAL")), _checkpoint(f.read("CHECKPT"))
        ran = []
        if accounts == "backed_out":
            step = f.run("utility/BACKOUT")
            if step.code:
                raise RuntimeError("the back-out failed")
            kept = {n for n in kept if n <= done}
            ran.append(_step(step))
        elif accounts == "restored":
            f.load_accounts(accounts_file())
            kept = set()
        before = f.read("JOURNAL")
        step = f.post(program, restart=start == "checkpoint", every=every)
        journal = f.read("JOURNAL")
        second = _journal(journal[len(before):] if start == "checkpoint" else journal)
        ran.append(_step(step))
        proof = _proof(night, balances(f.unload_accounts()), kept, second)
        suspense = [f.read("SUSPENSE")[at:at + RECORD] for at in range(0, len(f.read("SUSPENSE")), RECORD)]
        # A payment rejected between the checkpoint and the stop is written to REJECTS again by a restart from the checkpoint.
        known = {f"{no:06}" for no, _, _ in ACCOUNTS}
        rejects = [p.account for p in night.payments if p.cents is not None and p.account not in known]
        written = len(f.read("REJECTS")) // RECORD
        numeric = sum(p.cents for p in night.payments if p.cents is not None)
        held = [{"account": r[1:7].decode(), "reference": r[20:32].decode().strip()} for r in suspense]
        stopped = step.abend_line is not None
        return {"program": program, "start": start, "accounts_file": accounts, "ran": ran, "stopped": stopped, "code": None if stopped else step.code,
                "says": ran[-1]["says"], "read": len(night.payments) - (done if start == "checkpoint" else 0), **proof,
                "safe": not stopped and step.code in (0, 4) and not (proof["wrong"] or proof["twice"] or proof["never"]),
                "suspense": held, "missing_amount": dollars(night.total - numeric) if held and night.stated else "",
                "rejects": rejects, "rejects_again": 0 if stopped else written - len(rejects)}


def _edge_cases(first: int) -> list[Payment]:
    edges = [("100101", 0), ("100102", -1), ("100148", 999_999_999), ("100148", -999_999_999), ("999999", 1500), ("100142", 1), ("100142", 1)]
    return [Payment(first + i, account, pack(cents, 5), "EDGE CASE") for i, (account, cents) in enumerate(edges)]


def compare(night: Night, every: int) -> dict:
    """Both releases over the good payments of the night and some edge cases: the change may not alter anything else."""
    good = [Payment(i, p.account, p.amount, p.reference) for i, p in enumerate((p for p in night.payments if p.cents is not None), 1)]
    payments = tuple(good + _edge_cases(len(good) + 1))
    clean = Night(payments, len(payments), sum(p.cents or 0 for p in payments))
    seen = {}
    for release in ("released", "changed"):
        with job.folder() as f:
            f.load_accounts(accounts_file())
            f.write("PAYFILE", clean.file())
            step = f.post(release, restart=False, every=every)
            if step.abend_line:
                raise RuntimeError("the comparison run stopped")
            seen[release] = {"Accounts": f.unload_accounts(), "Journal": f.read("JOURNAL"), "Checkpoints": f.read("CHECKPT"),
                             "Rejects": f.read("REJECTS"), "Return code": str(step.code).encode(), "sysout": step.sysout}
    old, new = seen["released"], seen["changed"]
    files = [{"name": n, "bytes": len(old[n]), "same": old[n] == new[n]} for n in ("Accounts", "Journal", "Checkpoints", "Rejects", "Return code")]
    added = [line for line in new["sysout"] if line not in old["sysout"]]
    gone = [line for line in old["sysout"] if line not in new["sysout"]]
    return {"payments": len(payments), "edge_cases": len(payments) - len(good), "files": files, "same": all(f["same"] for f in files) and not gone,
            "report_added": added, "report_gone": gone}


def difference() -> list[dict]:
    out = []
    for line in difflib.unified_diff(source("released"), source("changed"), lineterm="", n=1):
        if not line.startswith(("---", "+++")):
            out.append({"mark": line[0] if line[0] in "+-@" else " ", "text": line if line[0] == "@" else line[1:]})
    return out


def change_record(night: Night, every: int, program: str, start: str, accounts: str) -> str:
    plan = restart(night, every, program, start, accounts)
    if not plan["safe"]:
        wrong = len(plan["wrong"])
        why = ("stops again at the same record" if plan["stopped"] else f"leaves {_many(wrong, 'account')} wrong" if wrong
               else "posts payments twice or not at all" if plan["twice"] or plan["never"] else "ends out of balance")
        raise Refused(f"The restart chosen in part 2 {why}. Choose a safe one there, then write the change record.")
    check = compare(night, every)
    if not check["same"]:
        raise Refused("There is no change record while the two programs give different results on good payments.")
    now = tonight(night, every)
    fault = next(c for c in now["cells"] if c["name"] == "PAY-AMOUNT")
    how = {"backed_out": f"Run BACKOUT: it takes back {_many(len(now['after_checkpoint']), 'update')} after record {now['checkpoint']}.",
           "restored": "Restore the account file from the copy taken before the job.", "as_left": "Leave the account file as it is."}[accounts]
    where = f"Restart PAYPOST after record {now['checkpoint']}." if start == "checkpoint" and now["checkpoint"] else "Run PAYPOST from the first record."
    held = [f"- Account {h['account']}, reference {h['reference'] or 'none'}" for h in plan["suspense"]]
    guess = ("Nothing is in suspense." if not held else "The file has no trailer total to suggest the amount. Ask the sender." if not night.stated else
             f"The trailer total leaves {plan['missing_amount']} for {'it' if len(held) == 1 else 'them together'}. Confirm with the sender before posting.")
    again = plan["rejects_again"]
    double = [f"- REJECTS holds {_many(again, 'payment')} twice, from before the stop and from the restart. Work each one once."] if again else []
    day = date(int(DATE[:4]), int(DATE[4:6]), int(DATE[6:]))
    return "\n".join([
        f"CHANGE RECORD: PAYPOST, payment file of {day:%d %B %Y}", "",
        "What happened", f"PAYPOST stopped at payment record {now['record']} of {now['payments']}, account {now['account']}. {now['run']['abend']}",
        f"PAY-AMOUNT held X'{fault['hex']}'. {fault['fault']}", "",
        "Program change", "PAYPOST tests PAY-AMOUNT for NUMERIC. A payment that fails goes to the SUSPENSE file, and the job goes on.", "",
        "Steps", "1. Install the changed PAYPOST.", f"2. {how}", f"3. {where}", "",
        "Evidence", f"Return code {plan['code']}. {plan['says']}.",
        f"All {plan['accounts']} account balances equal the opening balance less each good payment once.",
        f"On {check['payments']} good payments, {check['edge_cases']} of them edge cases, both programs wrote identical files.", "",
        "Left to do", *held, guess, *(f"- Account {r} is not on the account file, see REJECTS" for r in plan["rejects"]), *double, "",
        "Way back", "Restore the account file from the copy taken before the job and install the released PAYPOST again.",
    ])


def decode(copybook: str, text: str, ebcdic: bool, number: int, layout: str) -> dict:
    records = parse(copybook)
    chosen = next((r for r in records if r.name == layout.upper()), records[0])
    size = chosen.unit * chosen.occurs
    if not 1 <= size <= 4000:
        raise ValueError(f"The record is {size} bytes long. This reader takes 1 to 4000.")
    digits = "".join(text.split())
    if not digits:
        raise ValueError("Paste the record as hex digits, or choose a file.")
    try:
        data = bytes.fromhex(digits)
    except ValueError:
        raise ValueError("The record must be hex digits, two for each byte.") from None
    rows = [data[at:at + size] for at in range(0, len(data), size)]
    if len(data) == MAX_BYTES and len(rows) > 1 and len(rows[-1]) < size:
        rows.pop()  # The page sends the first 20,000 bytes of a file, so the last record is cut off, not bad.
    if not 1 <= number <= len(rows):
        raise ValueError(f"There {'is 1 record' if len(rows) == 1 else f'are {len(rows)} records'} in these bytes, so choose from 1 to {len(rows)}.")
    faulty = [i for i, row in enumerate(rows, 1) if any(c.fault for c in cells(chosen, row, ebcdic))]
    return {"layouts": [r.name for r in records], "layout": chosen.name, "length": size, "records": len(rows), "record": number,
            "faulty": faulty[:50], "cells": [vars(c) for c in cells(chosen, rows[number - 1], ebcdic)]}
