"""The two platforms side by side in SQLite, and every rule written as SQL."""

import difflib
import sqlite3
import threading
from datetime import UTC, datetime

from . import data

SCHEMA = """
CREATE TABLE account(id TEXT PRIMARY KEY, system TEXT, name TEXT, tax_id TEXT, postcode TEXT,
                     region TEXT, master_id TEXT);
CREATE TABLE pair(id INTEGER PRIMARY KEY, a TEXT, b TEXT, reason TEXT, decision TEXT);
CREATE TABLE old_rental(order_id TEXT, account_id TEXT, month TEXT);
CREATE TABLE old_invoice(invoice_id TEXT, account_id TEXT, month TEXT, amount INTEGER);
CREATE TABLE old_wear(patient TEXT, month TEXT, hours REAL);
CREATE TABLE lake_rental(order_id TEXT, account_id TEXT, month TEXT, device TEXT);
CREATE TABLE lake_invoice(invoice_id TEXT, account_id TEXT, month TEXT, amount INTEGER);
CREATE TABLE lake_wear(patient TEXT, month TEXT, hours REAL);
CREATE TABLE report(id TEXT PRIMARY KEY, name TEXT, kind TEXT, model TEXT,
                    parity TEXT, certified INTEGER, retired INTEGER);
CREATE TABLE log(at TEXT, actor TEXT, action TEXT, detail TEXT);
"""

# Both sides of a parity check return (row key, value).
OLD_RENTALS = """SELECT a.name, COUNT(*) FROM old_rental r
JOIN account a ON a.id=r.account_id GROUP BY a.name"""
NEW_RENTALS = """SELECT m.name, COUNT(*) FROM lake_rental r
JOIN account a ON a.id=r.account_id JOIN account m ON m.id=a.master_id GROUP BY m.id"""
OLD_REVENUE = """SELECT a.region, SUM(i.amount) FROM old_invoice i
JOIN account a ON a.id=i.account_id GROUP BY a.region"""
NEW_REVENUE = """SELECT m.region, SUM(i.amount) FROM lake_invoice i
JOIN account a ON a.id=i.account_id JOIN account m ON m.id=a.master_id GROUP BY m.region"""
OLD_WEAR = "SELECT month, ROUND(SUM(hours), 1) FROM old_wear GROUP BY month"
NEW_WEAR = "SELECT month, ROUND(SUM(hours), 1) FROM lake_wear GROUP BY month"

# Both sides of a parity check return (row key, value).
PARITY = {
    "rentals": (OLD_RENTALS, NEW_RENTALS),
    "revenue": (OLD_REVENUE, NEW_REVENUE),
    "wear": (OLD_WEAR, NEW_WEAR),
}

ONE_MASTER = """SELECT COUNT(*) - SUM(dup), COUNT(*) FROM (SELECT
(SELECT COUNT(DISTINCT master_id) FROM account b WHERE b.tax_id=a.tax_id) > 1 AS dup
FROM account a)"""
ONE_READING = "SELECT COUNT(DISTINCT patient || month), COUNT(*) FROM lake_wear"
HAS_DEVICE = "SELECT SUM(device <> ''), COUNT(*) FROM lake_rental"

QUALITY = [
    ("Clinic account", "One master record per tax ID", ONE_MASTER),
    ("Wear reading", "One reading per patient per month", ONE_READING),
    ("Rental order", "Every rental names a device serial", HAS_DEVICE),
]


class Refused(Exception):
    pass


def _norm(name):
    drop = {"pllc", "llc", "ctr", "center", "inc"}
    return "".join(w for w in name.lower().replace(".", "").split() if w not in drop)


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            db = sqlite3.connect(":memory:", check_same_thread=False)
            db.executescript(SCHEMA)
            for aid, system, name, tax, post in data.ACCOUNTS:
                db.execute("INSERT INTO account VALUES(?,?,?,?,?,?,?)",
                           (aid, system, name, tax, post, data.REGION[post], aid))
            rentals, invoices, wear = data.rows()
            for order, account, month, device in rentals:
                master = data.OLD_ALIASES.get(account, account)
                db.execute("INSERT INTO old_rental VALUES(?,?,?)", (order, master, month))
                db.execute("INSERT INTO lake_rental VALUES(?,?,?,?)",
                           (order, account, month, device))
            for inv, account, month, amount in invoices:
                master = data.OLD_ALIASES.get(account, account)
                db.execute("INSERT INTO old_invoice VALUES(?,?,?,?)", (inv, master, month, amount))
                db.execute("INSERT INTO lake_invoice VALUES(?,?,?,?)", (inv, account, month, amount))
            db.executemany("INSERT INTO old_wear VALUES(?,?,?)", wear)
            db.executemany("INSERT INTO lake_wear VALUES(?,?,?)", wear)
            # The new ingestion ran the November file twice for part of the month.
            db.executemany("INSERT INTO lake_wear VALUES(?,?,?)",
                           [w for w in wear if w[1] == data.MONTHS[-1]][:12])
            for rid, name, kind, model in data.REPORTS:
                db.execute("INSERT INTO report VALUES(?,?,?,?,'not run',0,0)",
                           (rid, name, kind, model))
            for (a, na, ta, pa), (b, nb, tb, pb) in self._candidates():
                score = difflib.SequenceMatcher(None, _norm(na), _norm(nb)).ratio()
                same_tax = ta == tb
                if pa == pb and (same_tax or score > 0.7):
                    reason = (f"Name match {round(score * 100)}%, same postcode, "
                              + ("same tax ID" if same_tax else "DIFFERENT tax ID"))
                    db.execute("INSERT INTO pair(a,b,reason,decision) VALUES(?,?,?,'open')",
                               (a, b, reason))
            self.db = db
            self.submission = dict(data.SUBMISSION, published=False)
            self.log("system", "Sample data loaded", "Old warehouse and new lakehouse")

    @staticmethod
    def _candidates():
        acc = [(a, n, t, p) for a, _, n, t, p in data.ACCOUNTS]
        return [(x, y) for i, x in enumerate(acc) for y in acc[i + 1:]]

    def q(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def log(self, actor, action, detail):
        at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
        self.db.execute("INSERT INTO log VALUES(?,?,?,?)", (at, actor, action, detail))

    def _report(self, rid):
        row = self.q("SELECT name,kind,model,parity,certified,retired FROM report WHERE id=?", rid)
        if not row:
            raise KeyError(rid)
        return dict(zip(("name", "kind", "model", "parity", "certified", "retired"), row[0]))

    def compare(self, rid):
        old_sql, new_sql = PARITY[self._report(rid)["kind"]]
        old, new = dict(self.q(old_sql)), dict(self.q(new_sql))
        return [{"key": k, "old": old.get(k), "new": new.get(k), "match": old.get(k) == new.get(k)}
                for k in sorted(old.keys() | new.keys())]

    def parity(self, rid):
        with self.lock:
            rows = self.compare(rid)
            bad = sum(not r["match"] for r in rows)
            differ = "1 row differs" if bad == 1 else f"{bad} rows differ"
            result = f"failed: {differ}" if bad else "passed"
            self.db.execute("UPDATE report SET parity=? WHERE id=?", (result, rid))
            self.log("platform lead", "Parity check", f"{self._report(rid)['name']}: {result}")
            return {"result": result, "rows": rows}

    def certify(self, rid):
        with self.lock:
            report = self._report(rid)
            if any(not r["match"] for r in self.compare(rid)) or report["parity"] != "passed":
                raise Refused("Run the parity check and get a pass before certifying.")
            self.db.execute("UPDATE report SET certified=1 WHERE id=?", (rid,))
            self.log("platform lead", "Model certified", report["model"])

    def retire(self, rid):
        with self.lock:
            report = self._report(rid)
            if not report["certified"]:
                raise Refused("Certify the replacement model before retiring the old report.")
            self.db.execute("UPDATE report SET retired=1 WHERE id=?", (rid,))
            self.log("platform lead", "Legacy report retired", report["name"])

    def decide(self, pair_id, decision):
        with self.lock:
            row = self.q("SELECT a,b,decision FROM pair WHERE id=?", pair_id)
            if not row:
                raise KeyError(pair_id)
            a, b, current = row[0]
            if current != "open":
                raise Refused("This pair already has a decision.")
            tax = [self.q("SELECT tax_id FROM account WHERE id=?", i)[0][0] for i in (a, b)]
            if decision == "merge":
                if tax[0] != tax[1]:
                    raise Refused("Tax IDs differ, so these are two legal entities. "
                                  "The data standard does not allow this merge.")
                self.db.execute("UPDATE account SET master_id="
                                "(SELECT master_id FROM account WHERE id=?) WHERE id=?", (a, b))
            self.db.execute("UPDATE pair SET decision=? WHERE id=?", (decision, pair_id))
            self.log("CRM administrator", f"Steward decision: {decision}", f"{a} and {b}")

    def fix_wear(self):
        with self.lock:
            before = self.q("SELECT COUNT(*) FROM lake_wear")[0][0]
            self.db.execute("DELETE FROM lake_wear WHERE rowid NOT IN "
                            "(SELECT MIN(rowid) FROM lake_wear GROUP BY patient, month)")
            removed = before - self.q("SELECT COUNT(*) FROM lake_wear")[0][0]
            self.log("platform engineer", "Repeated load removed", f"{removed} wear readings")
            return removed

    def quality(self):
        out = []
        owners = {d[0]: d for d in data.DOMAINS}
        for domain, rule, sql in QUALITY:
            good, total = self.q(sql)[0]
            score = round(100 * good / total, 1)
            _, owner, steward, threshold = owners[domain]
            out.append({"domain": domain, "rule": rule, "owner": owner, "steward": steward,
                        "score": score, "threshold": threshold, "ok": score >= threshold,
                        "sql": sql})
        return out

    def check_submission(self):
        s = self.submission
        certified = {m for (m,) in self.q("SELECT model FROM report WHERE certified=1")}
        needed = max((data.FIELDS[f] for f in s["fields"]), key=data.LABELS.index)
        phi = needed == "PHI"
        return [
            {"rule": "Built on a certified model", "ok": s["model"] in certified,
             "fix": "Certify Therapy adherence on the Move to Fabric tab, then apply fixes."},
            {"rule": f"Sensitivity label is {needed} or higher",
             "ok": data.LABELS.index(s["label"]) >= data.LABELS.index(needed),
             "fix": f"Label the report {needed}."},
            {"rule": "Row-level security for patient data",
             "ok": not phi or s["row_level_security"],
             "fix": "Each clinic sees only its own patients."},
            {"rule": "No outside sharing of patient data (DLP)",
             "ok": not phi or not s["shared_outside"], "fix": "Turn off outside sharing."},
            {"rule": "A named owner", "ok": bool(s["owner"]), "fix": "Name the business owner."},
        ]

    def apply_fixes(self):
        with self.lock:
            if not self.q("SELECT 1 FROM report WHERE model='Therapy adherence' AND certified=1"):
                raise Refused("Certify the Therapy adherence model first: "
                              "Move to Fabric tab, Patient wear hours.")
            self.submission.update(model="Therapy adherence", label="PHI",
                                   row_level_security=True, shared_outside=False,
                                   owner="Director of Clinical Operations")
            self.log("analyst", "Report fixed", self.submission["title"])

    def publish(self):
        with self.lock:
            failed = [c["rule"] for c in self.check_submission() if not c["ok"]]
            if failed:
                self.log("publish gate", "Publish blocked", "; ".join(failed))
                raise Refused("Blocked: " + "; ".join(failed))
            self.submission["published"] = True
            self.log("publish gate", "Report published", self.submission["title"])

    def state(self):
        with self.lock:
            reports = [dict(self._report(r), id=r) for r, *_ in data.REPORTS]
            names = dict(self.q("SELECT id, name || ' (' || system || ' ' || id || ')' "
                                "FROM account"))
            pairs = [{"id": i, "a": names[a], "b": names[b], "reason": r, "decision": d}
                     for i, a, b, r, d in self.q("SELECT id,a,b,reason,decision FROM pair")]
            logs = [dict(zip(("at", "actor", "action", "detail"), r))
                    for r in self.q("SELECT * FROM log ORDER BY rowid DESC")]
            return {"reports": reports, "pairs": pairs, "quality": self.quality(),
                    "submission": self.submission, "checks": self.check_submission(), "log": logs}
