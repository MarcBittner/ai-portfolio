"""Run the repairs that need no decision, and survive a project system that stops answering."""

import sqlite3

from .checks import build_report, candidates, rows, wanted_pair
from .tables import Settings, Tables, clean_time, dump, load, usd

SYSTEMS = ("answers", "silent_after_save", "silent_before_save")


class NoAnswer(Exception):
    pass


class Systems:
    """Stand-ins for the CRM, project, invoice and mail systems, all on the same tables."""

    def __init__(self, db: sqlite3.Connection, now: str, mode: str = "answers"):
        self.db, self.now, self.mode, self.calls = db, now, mode, 0
        self.last: dict[str, int] = {}

    def new_id(self, table: str, column: str, prefix: str) -> str:
        n = self.last.get(table, 9000) + 1
        while self.db.execute(f"SELECT 1 FROM {table} WHERE {column} = ?", (f"{prefix}-{n}",)).fetchone():
            n += 1
        self.last[table] = n
        return f"{prefix}-{n}"

    def find_project(self, ref: str) -> str | None:
        row = self.db.execute("SELECT project_id FROM projects WHERE external_ref = ? AND status != 'cancelled' "
                              "ORDER BY created_at, project_id", (ref,)).fetchone()
        return row[0] if row else None

    def create_project(self, ref, account_id, service, source_lang, target_lang) -> str:
        self.calls += 1
        silent = self.calls == 2
        if silent and self.mode == "silent_before_save":
            raise NoAnswer
        project_id = self.new_id("projects", "project_id", "P")
        self.db.execute("INSERT INTO projects VALUES (?,?,?,?,?,?,?,'repair','open')",
                        (project_id, ref, account_id, service, source_lang, target_lang, self.now))
        if silent and self.mode == "silent_after_save":
            raise NoAnswer
        return project_id

    def do(self, a: dict) -> str:
        """Everything except creating a project; returns what was written."""
        db, op = self.db, a["op"]
        if op == "link_project":
            db.execute("UPDATE projects SET external_ref = ? WHERE project_id = ? AND external_ref = ''",
                       (a["deal_id"], a["project_id"]))
            return f"{a['project_id']} now carries {a['deal_id']}"
        if op == "move_project":
            db.execute("UPDATE projects SET account_id = ? WHERE project_id = ?", (a["account_id"], a["project_id"]))
            return a["label"].replace("Move", "Moved", 1)
        if op == "create_deal":
            r = rows(db, "SELECT * FROM requests WHERE request_id = ?", a["request_id"])[0]
            deal_id = self.new_id("deals", "deal_id", "D")
            db.execute("INSERT INTO deals VALUES (?,?,?,?,?)",
                       (deal_id, r["request_id"], r["account_id"], self.now, r["quote"]))
            return f"Created {deal_id}"
        if op == "create_invoice":
            project_id = self.find_project(a["deal_id"])
            price = db.execute("SELECT amount FROM deals WHERE deal_id = ?", (a["deal_id"],)).fetchone()[0]
            invoice_id = self.new_id("invoices", "invoice_id", "INV")
            db.execute("INSERT INTO invoices VALUES (?,?,?,?)", (invoice_id, project_id, price, self.now))
            return f"{invoice_id} for {project_id}, ${usd(price)}"
        if op in ("send_confirmation", "told_by_phone"):
            to = db.execute("SELECT contact_email FROM requests r JOIN deals d USING (request_id) WHERE deal_id = ?",
                            (a["deal_id"],)).fetchone()[0]
            status = "queued" if op == "send_confirmation" else "by phone"
            db.execute("INSERT INTO emails VALUES (?,?,?,?,?)",
                       (self.new_id("emails", "email_id", "E"), a["deal_id"], to, status, self.now))
            return f"Confirmation queued for {to}" if status == "queued" else "Noted: client told by phone"
        if op == "mark_separate":
            r = rows(db, "SELECT * FROM requests r JOIN deals d USING (request_id) WHERE deal_id = ?", a["deal_id"])[0]
            loose = candidates(db, r)
            for p in loose:
                db.execute("UPDATE projects SET external_ref = 'separate' WHERE project_id = ?", (p["project_id"],))
            return f"{', '.join(p['project_id'] for p in loose)} marked as separate work"
        if op == "cancel_project":
            db.execute("UPDATE projects SET status = 'cancelled' WHERE project_id = ?", (a["project_id"],))
            return f"{a['project_id']} cancelled"
        if op == "refund":
            db.execute("UPDATE payments SET status = 'refunded' WHERE deal_id = ? AND status = 'succeeded' "
                       "AND ? IN ('', payment_id)", (a["deal_id"], a["payment_id"]))
            return a["label"].replace("Refund", "Refunded", 1)
        if op == "set_date":
            db.execute("UPDATE requests SET needed_by = ? WHERE request_id = "
                       "(SELECT request_id FROM deals WHERE deal_id = ?)", (a["date"], a["deal_id"]))
            return f"New date {a['date']}"
        if op == "set_language":
            db.execute("UPDATE projects SET source_lang = ?, target_lang = ? WHERE project_id = ?",
                       (a["source_lang"], a["target_lang"], a["project_id"]))
            return f"{a['project_id']} is now {a['source_lang']} to {a['target_lang']}"
        if op == "set_invoice":
            db.execute("UPDATE invoices SET amount = ? WHERE invoice_id = ?",
                       (round(float(a["amount"]) * 100), a["invoice_id"]))
            return f"{a['invoice_id']} is now ${usd(round(float(a['amount']) * 100))}"
        if op == "set_deal_client":
            db.execute("UPDATE deals SET account_id = ? WHERE deal_id = ?", (a["account_id"], a["deal_id"]))
            return f"{a['deal_id']} now belongs to {a['account_id']}"
        raise ValueError(f"unknown action {op}")


def run_safe(tables: Tables, s: Settings, journal: list[dict], mode: str) -> dict:
    db = load(tables)
    systems = Systems(db, s.as_of, mode)
    journal = [dict(j) for j in journal]

    def note(request_id, op, state, text):
        journal.append({"request_id": request_id, "op": op, "state": state, "text": text})

    # A call without an answer is an open question. Ask the project system before sending anything again.
    for j in [j for j in journal if j["state"] == "unknown"]:
        j["state"] = "settled"
        project_id = systems.find_project(j["ref"])
        if project_id:
            note(j["request_id"], "look_up", "found",
                 f"{project_id} already carries {j['ref']}. The lost call had worked. Nothing sent again")
        else:
            note(j["request_id"], "look_up", "absent", f"Nothing under {j['ref']}. The lost call had not worked. Safe to send again")

    stopped = False
    for item in build_report(db, s)["items"]:
        for step in [x for b in item["breaks"] for x in b["steps"]]:
            if step["op"] != "create_project":
                note(item["request_id"], step["op"], "done", systems.do(step))
                continue
            try:
                project_id = systems.create_project(step["deal_id"], step["account_id"], step["service"],
                                                    step["source_lang"], step["target_lang"])
                note(item["request_id"], step["op"], "done", f"Created {project_id} with reference {step['deal_id']}")
            except NoAnswer:
                note(item["request_id"], step["op"], "unknown",
                     f"Asked for a project for {step['deal_id']}. No answer. It may or may not exist")
                journal[-1]["ref"] = step["deal_id"]
                stopped = True
                break
        if stopped:
            break
    return {"tables": dump(db), "journal": journal, "stopped": stopped}


def decide(tables: Tables, s: Settings, journal: list[dict], request_id: str, choice: dict) -> dict:
    """Carry out a person's decision, but only one that this request still offers."""
    db = load(tables)
    item = next((i for i in build_report(db, s)["items"] if i["request_id"] == request_id), None)
    offered = [c for b in (item or {"breaks": []})["breaks"] for c in b["choices"]]
    asked = {k: v for k, v in choice.items() if k not in ("date", "label", "needs")}
    match = next((c for c in offered if asked == {k: v for k, v in c.items() if k not in ("label", "needs")}), None)
    if not match:
        raise ValueError("This request no longer offers that choice. Look at it again.")
    match = dict(match)
    if match["op"] == "set_date":
        match["date"] = clean_time(str(choice.get("date") or ""))
        if match["date"] <= s.as_of:
            raise ValueError(f"The new date must be after {s.as_of}.")
    text = Systems(db, s.as_of).do(match)
    entry = {"request_id": request_id, "op": match["op"], "state": "decided", "text": text}
    return {"tables": dump(db), "journal": [*journal, entry]}


def loose_twin(db: sqlite3.Connection, r: dict, s: Settings) -> bool:
    """Is there a hand-made project for the same work, still without a deal number?"""
    return bool(db.execute("""
        SELECT 1 FROM projects WHERE account_id = ? AND external_ref = '' AND service = ? AND created_at >= ?
          AND status != 'cancelled' AND UPPER(source_lang) = ? AND UPPER(target_lang) = ? LIMIT 1
    """, (r["account_id"], r["service"], r["submitted_at"], *wanted_pair(r, s))).fetchone())


def replay_everything(tables: Tables, s: Settings) -> dict:
    """Compare on copies: send every failed payment event again, or run the plan."""
    before = [i for i in build_report(load(tables), s)["items"] if any(b["kind"] == "no_project" for b in i["breaks"])]

    def judge(db):
        got = {"right": 0, "second_project": 0, "refused": 0, "date_passed": 0}
        for i in before:
            r = rows(db, "SELECT * FROM requests WHERE request_id = ?", i["request_id"])[0]
            if not Systems(db, s.as_of).find_project(i["deal_id"]):
                got["refused"] += 1
            elif loose_twin(db, r, s):
                got["second_project"] += 1
            elif r["needed_by"] <= s.as_of:
                got["date_passed"] += 1
            else:
                got["right"] += 1
        return got

    db = load(tables)
    systems = Systems(db, s.as_of)
    for i in before:
        r = rows(db, "SELECT * FROM requests WHERE request_id = ?", i["request_id"])[0]
        source, target = wanted_pair(r, s)
        if source and target:
            systems.create_project(i["deal_id"], r["account_id"], r["service"], source, target)
    replay = judge(db)
    planned = judge(load(run_safe(tables, s, [], "answers")["tables"]))
    # The plan refuses nothing: what it does not create, it holds for a person.
    planned["held"], planned["refused"] = planned["refused"], 0
    return {"requests": len(before), "replay": replay, "plan": planned}
