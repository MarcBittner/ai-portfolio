"""Build tables and edit checks from the specification, validate them, and run the study's data work."""
import csv
import hashlib
import io
import json
import re
import sqlite3
from datetime import date, timedelta
from statistics import median

from . import spec

SQL_TYPES = {"int": "INTEGER", "text": "TEXT", "date": "TEXT"}
MAX_LAB_ROWS = 200


class Refused(Exception):
    pass


def create_tables(db, forms):
    for form, (_, fields) in forms.items():
        cols = ", ".join(f"{name} {SQL_TYPES[t]}" for name, t in fields.items())
        db.execute(f"CREATE TABLE {form} (subject TEXT PRIMARY KEY, {cols})")


def check_sql(c):
    """The SQL one edit check runs. It returns the subjects that must be queried."""
    t, f = c["form"], c["field"]
    blank = f"(t.{f} IS NULL OR t.{f} = '')"
    if c["kind"] == "required":
        return f"SELECT t.subject FROM {t} t WHERE {blank}"
    if c["kind"] == "required_if":
        other, value = c["when"]
        return f"SELECT t.subject FROM {t} t WHERE t.{other} = '{value}' AND {blank}"
    if c["kind"] == "range":
        return f"SELECT t.subject FROM {t} t WHERE t.{f} < {int(c['lo'])} OR t.{f} > {int(c['hi'])}"
    ref_t, ref_f = c["ref"]
    join = f"SELECT t.subject FROM {t} t JOIN {ref_t} r ON r.subject = t.subject"
    if c["kind"] == "not_before":
        return f"{join} WHERE t.{f} {'<=' if c.get('strict') else '<'} r.{ref_f}"
    days = f"julianday(t.{f}) - julianday(r.{ref_f})"
    return f"{join} WHERE {days} < {int(c['lo'])} OR {days} > {int(c['hi'])}"


def test_cases(c):
    """Boundary records derived from the written rule, never from the programmed SQL."""
    base = date(2026, 1, 15)
    day = lambda n: (base + timedelta(days=n)).isoformat()
    if c["kind"] == "range":
        lo, hi = c["lo"], c["hi"]
        return [(f"value {v}", {c["field"]: v}, {}, v < lo or v > hi) for v in (lo - 1, lo, hi, hi + 1)]
    if c["kind"] == "required":
        return [("left blank", {c["field"]: ""}, {}, True), ("answered", {c["field"]: "No"}, {}, False)]
    if c["kind"] == "required_if":
        other, value = c["when"]
        return [(f"{other} {value}, blank", {other: value, c["field"]: ""}, {}, True),
                (f"{other} {value}, filled", {other: value, c["field"]: "text"}, {}, False),
                (f"{other} No, blank", {other: "No", c["field"]: ""}, {}, False)]
    ref = {c["ref"][1]: day(0)}
    if c["kind"] == "not_before":
        return [(label, {c["field"]: day(n)}, ref, n < 0)
                for label, n in (("day before", -1), ("same day", 0), ("day after", 1))]
    return [(f"day {n}", {c["field"]: day(n)}, ref, n < c["lo"] or n > c["hi"])
            for n in (c["lo"] - 1, c["lo"], c["hi"], c["hi"] + 1)]


def run_case(forms, built, row, ref_row):
    db = sqlite3.connect(":memory:")
    create_tables(db, forms)
    for form, values in ((built["form"], row), (built.get("ref", (None,))[0], ref_row)):
        if form:
            keys = ["subject", *values]
            db.execute(f"INSERT INTO {form} ({', '.join(keys)}) VALUES ({', '.join('?' * len(keys))})",
                       ["T", *values.values()])
    fired = db.execute(check_sql(built)).fetchone() is not None
    db.close()
    return fired


class Study:
    def __init__(self):
        self.forms = {k: (label, dict(fields)) for k, (label, fields) in spec.FORMS.items()}
        self.rules = {c["id"]: dict(c) for c in spec.CHECKS}
        self.built = {cid: {**c, **spec.DRAFT_DEFECTS.get(cid, {})} for cid, c in self.rules.items()}
        self.endpoints = list(spec.ENDPOINTS)
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        create_tables(self.db, self.forms)
        for s in spec.SUBJECTS:
            self.db.execute("INSERT INTO dm VALUES (?,?,?,?)", s[:4])
            self.db.execute("INSERT INTO proc VALUES (?,?,?,?,?,?)", (s[0], *s[4:9]))
            self.db.execute("INSERT INTO fu VALUES (?,?,?,?,?)", (s[0], *s[9:]))
        self.live = False
        self.amended = False
        self.lab_loaded = False
        self.validation = None
        self.queries = []
        self.audit = []
        self.snapshot = None

    def require(self, user, action):
        u = spec.USERS.get(user)
        if not u:
            raise Refused("Unknown user.")
        if action not in spec.ROLES[u["role"]]:
            raise Refused(f"Refused: a {u['role']} may not do this ({spec.ACTIONS[action].lower()}).")
        return u

    def log(self, user, what, old="", new="", reason=""):
        prev = self.audit[-1]["hash"] if self.audit else "0" * 64
        entry = {"n": len(self.audit) + 1, "on": spec.TODAY, "who": spec.USERS[user]["name"], "what": what,
                 "old": str(old), "new": str(new), "reason": reason}
        entry["hash"] = hashlib.sha256((prev + json.dumps(entry, sort_keys=True)).encode()).hexdigest()
        self.audit.append(entry)

    def audit_intact(self):
        prev = "0" * 64
        for e in self.audit:
            body = {k: v for k, v in e.items() if k != "hash"}
            prev = hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()
            if prev != e["hash"]:
                return False
        return True

    def validate(self):
        results = []
        for cid, rule in self.rules.items():
            cases = []
            for label, row, ref_row, expected in test_cases(rule):
                fired = run_case(self.forms, self.built[cid], row, ref_row)
                cases.append({"case": label, "expected": expected, "fired": fired, "ok": fired == expected})
            results.append({"id": cid, "ok": all(c["ok"] for c in cases), "cases": cases})
        self.validation = results
        return results

    def run_validation(self, user):
        self.require(user, "validate")
        self.validate()

    def passed(self):
        return self.validation is not None and all(r["ok"] for r in self.validation)

    def rebuild(self, user, cid):
        self.require(user, "validate")
        if self.live:
            raise Refused("The database is live. Change it through an amendment.")
        if cid not in self.rules:
            raise Refused("Unknown check.")
        old = check_sql(self.built[cid])
        self.built[cid] = dict(self.rules[cid])
        self.log(user, f"{cid} reprogrammed from the specification", old, check_sql(self.built[cid]))
        self.validate()

    def go_live(self, user):
        self.require(user, "validate")
        if not self.passed():
            raise Refused("Not signed off: run validation and clear every failed test case first.")
        if not self.live:
            self.live = True
            cases = sum(len(r["cases"]) for r in self.validation)
            self.log(user, f"Build signed off and live: {len(self.built)} checks, {cases} test cases passed")
            self.run_checks()

    def value(self, subject, form, field):
        row = self.db.execute(f"SELECT {field} FROM {form} WHERE subject = ?", (subject,)).fetchone()
        return "" if row is None or row[0] is None else row[0]

    def add_query(self, subject, source, form, field, text):
        entered = self.value(subject, "fu", "visit_date") or spec.TODAY
        self.queries.append({"id": f"Q{len(self.queries) + 1:03d}", "subject": subject, "site": subject.split("-")[0],
                             "source": source, "form": form, "field": field, "text": text, "status": "Open",
                             "age_days": (date.fromisoformat(spec.TODAY) - date.fromisoformat(entered)).days,
                             "answer": ""})

    def run_checks(self):
        hits = set()
        for cid, c in self.built.items():
            for (subject,) in self.db.execute(check_sql(c)).fetchall():
                hits.add((subject, cid))
        known = {(q["subject"], q["source"]) for q in self.queries if q["status"] != "Closed"}
        for subject, cid in sorted(hits - known):
            c = self.built[cid]
            self.add_query(subject, cid, c["form"], c["field"], c["text"])
        for q in self.queries:
            if q["source"] in self.built and q["status"] == "Open" and (q["subject"], q["source"]) not in hits:
                q["status"], q["answer"] = "Closed", "Closed by the system: the check no longer fires."

    def query(self, qid, status):
        q = next((q for q in self.queries if q["id"] == qid), None)
        if not q or q["status"] != status:
            raise Refused(f"That query is not {status.lower()}.")
        return q

    def answer(self, user, qid, value, reason):
        u = self.require(user, "answer")
        q = self.query(qid, "Open")
        if u["site"] != q["site"]:
            raise Refused(f"Refused: {u['name']} is assigned to site {u['site']}, not site {q['site']}.")
        reason = reason.strip()
        if not reason:
            raise Refused("A reason for the change is required.")
        kind = self.forms[q["form"]][1][q["field"]]
        value = value.strip()
        try:
            if value and kind == "int":
                value = int(value)
            if value and kind == "date":
                value = date.fromisoformat(value).isoformat()
        except ValueError:
            raise Refused(f"{q['field']} needs a {'whole number' if kind == 'int' else 'date as YYYY-MM-DD'}.") from None
        old = self.value(q["subject"], q["form"], q["field"])
        if value != "" and value != old:
            self.db.execute(f"UPDATE {q['form']} SET {q['field']} = ? WHERE subject = ?", (value, q["subject"]))
            self.log(user, f"{q['subject']} {q['form']}.{q['field']}", old, value, reason)
        else:
            self.log(user, f"{qid} answered without a data change", reason=reason)
        q["status"], q["answer"] = "Answered", reason

    def still_fires(self, q):
        c = self.built.get(q["source"])
        return bool(c) and (q["subject"],) in self.db.execute(check_sql(c)).fetchall()

    def close(self, user, qid):
        self.require(user, "close")
        q = self.query(qid, "Answered")
        q["status"] = "Closed"
        note = "closed, value still outside the rule and accepted as confirmed" if self.still_fires(q) else "closed"
        self.log(user, f"{qid} {note}")

    def metrics(self):
        by_site = []
        for site, name in spec.SITES.items():
            mine = [q for q in self.queries if q["site"] == site]
            ages = [q["age_days"] for q in mine if q["status"] != "Closed"]
            by_site.append({"site": name, "total": len(mine), "open": sum(q["status"] == "Open" for q in mine),
                            "answered": sum(q["status"] == "Answered" for q in mine),
                            "closed": sum(q["status"] == "Closed" for q in mine),
                            "median_age": median(ages) if ages else 0})
        return by_site

    def load_lab(self, user, text):
        """Pre-process an external ECG file: reject bad rows with a reason, load the rest, reconcile with the CRF."""
        self.require(user, "load")
        if not self.live:
            raise Refused("Sign off the build before loading study data.")
        reader = csv.DictReader(io.StringIO(text.strip()))
        if reader.fieldnames != ["subject", "recorded_on", "longest_af_seconds"]:
            raise Refused("The header must be subject,recorded_on,longest_af_seconds.")
        rows = list(reader)
        if len(rows) > MAX_LAB_ROWS:
            raise Refused(f"At most {MAX_LAB_ROWS} rows.")
        known = {s for (s,) in self.db.execute("SELECT subject FROM dm")}
        self.db.execute("CREATE TABLE IF NOT EXISTS lab (subject TEXT, recorded_on TEXT, longest_af_seconds INTEGER)")
        self.db.execute("DELETE FROM lab")
        report, seen = [], set()
        for line, r in enumerate(rows, start=2):
            subject, on, seconds = ((r[k] or "").strip() for k in reader.fieldnames)
            problem = ""
            if subject not in known:
                problem = "subject is not in the study database"
            elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", on) or not _is_date(on):
                problem = "date is not YYYY-MM-DD"
            elif not re.fullmatch(r"\d{1,6}", seconds):
                problem = "seconds is not a whole number"
            elif (subject, on) in seen:
                problem = "duplicate of an earlier row"
            seen.add((subject, on))
            report.append({"line": line, "subject": subject, "recorded_on": on, "seconds": seconds,
                           "loaded": not problem, "problem": problem})
            if not problem:
                self.db.execute("INSERT INTO lab VALUES (?,?,?)", (subject, on, int(seconds)))
        mismatched = self.db.execute(
            "SELECT DISTINCT l.subject FROM lab l JOIN fu f ON f.subject = l.subject "
            "WHERE l.longest_af_seconds >= 30 AND f.af_recurrence = 'No' ORDER BY 1").fetchall()
        raised = []
        for (subject,) in mismatched:
            if not any(q["subject"] == subject and q["source"] == "LAB" and q["status"] != "Closed"
                       for q in self.queries):
                self.add_query(subject, "LAB", "fu", "af_recurrence",
                               "The core lab file shows 30 seconds or more of AF, the form says no recurrence.")
                raised.append(subject)
        loaded = sum(r["loaded"] for r in report)
        self.lab_loaded = True
        self.log(user, f"ECG file loaded: {loaded} rows in, {len(report) - loaded} rejected")
        return {"rows": report, "loaded": loaded, "rejected": len(report) - loaded, "queries_raised": raised}

    def impact(self):
        """What the amendment would do, measured by running the amended checks on the data already entered."""
        a = spec.AMENDMENT
        copy = sqlite3.connect(":memory:")
        self.db.backup(copy)
        form, field, kind = a["new_field"]
        if not self.amended:
            copy.execute(f"ALTER TABLE {form} ADD COLUMN {field} {SQL_TYPES[kind]}")
        rows = []
        changed = {cid: {**self.rules[cid], **patch} for cid, patch in a["changes"].items()}
        changed[a["new_check"]["id"]] = a["new_check"]
        for cid, rule in changed.items():
            before = set() if cid not in self.built else {s for (s,) in copy.execute(check_sql(self.built[cid]))}
            after = {s for (s,) in copy.execute(check_sql(rule))}
            rows.append({"check": cid, "form": self.forms[rule["form"]][0], "change": rule["kind"],
                         "new_hits": sorted(after - before), "cleared": sorted(before - after),
                         "test_cases": len(test_cases(rule)), "sql": check_sql(rule)})
        copy.close()
        have = {f"{f}.{n}" for f, (_, fields) in self.forms.items() for n in fields}
        endpoints = [{"name": e["name"], "fields": e["fields"],
                      "missing": [x for x in e["fields"] if x not in have]}
                     for e in self.endpoints + ([] if self.amended else [a["new_endpoint"]])]
        return {"id": a["id"], "text": a["text"], "applied": self.amended, "checks": rows, "endpoints": endpoints,
                "migration": f"ALTER TABLE {form} ADD COLUMN {field} {SQL_TYPES[kind]}"}

    def amend(self, user):
        self.require(user, "amend")
        if not self.live:
            raise Refused("An amendment changes a live database. Sign off the build first.")
        if self.amended:
            raise Refused("Amendment 2 is already applied.")
        a = spec.AMENDMENT
        form, field, kind = a["new_field"]
        self.db.execute(f"ALTER TABLE {form} ADD COLUMN {field} {SQL_TYPES[kind]}")
        self.forms[form][1][field] = kind
        for cid, patch in a["changes"].items():
            self.rules[cid].update(patch, text=_amended_text(cid))
            self.built[cid] = dict(self.rules[cid])
        new = a["new_check"]
        self.rules[new["id"]] = dict(new)
        self.built[new["id"]] = dict(new)
        self.endpoints.append(a["new_endpoint"])
        self.amended = True
        self.validate()
        self.log(user, f"{a['id']} applied: field {form}.{field} added, {len(a['changes'])} checks changed, 1 added")
        self.run_checks()

    def take_snapshot(self, user):
        self.require(user, "snapshot")
        if not self.live:
            raise Refused("There is nothing to snapshot before the build is signed off.")
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["STUDYID", "SITEID", "SUBJID", "FORM", "ITEM", "VALUE"])
        for form, (_, fields) in self.forms.items():
            for row in self.db.execute(f"SELECT subject, {', '.join(fields)} FROM {form} ORDER BY subject"):
                for item, value in zip(fields, row[1:], strict=True):
                    writer.writerow(["AF-01", row[0].split("-")[0], row[0], form.upper(), item.upper(),
                                     "" if value is None else value])
        data = out.getvalue()
        self.snapshot = {"file": data, "rows": data.count("\n") - 1,
                         "sha256": hashlib.sha256(data.encode()).hexdigest(),
                         "open_queries": sum(q["status"] != "Closed" for q in self.queries)}
        self.log(user, f"Snapshot taken: {self.snapshot['rows']} values, sha256 {self.snapshot['sha256'][:16]}")

    def state(self):
        results = {r["id"]: r for r in self.validation or []}
        return {
            "study": spec.STUDY, "today": spec.TODAY, "live": self.live, "passed": self.passed(),
            "validated": self.validation is not None, "amended": self.amended, "lab_loaded": self.lab_loaded,
            "users": spec.USERS, "roles": spec.ROLES, "actions": spec.ACTIONS,
            "forms": [{"id": k, "label": label, "fields": fields} for k, (label, fields) in self.forms.items()],
            "checks": [{"id": cid, "text": c["text"], "form": self.forms[c["form"]][0], "field": c["field"],
                        "sql": check_sql(self.built[cid]), "result": results.get(cid)}
                       for cid, c in self.rules.items()],
            "queries": self.queries, "metrics": self.metrics(), "lab_file": spec.LAB_FILE,
            "impact": self.impact(), "audit": self.audit, "audit_intact": self.audit_intact(),
            "snapshot": {k: v for k, v in self.snapshot.items() if k != "file"} if self.snapshot else None,
        }


def _is_date(s):
    try:
        date.fromisoformat(s)
    except ValueError:
        return False
    return True


def _amended_text(cid):
    return {"EC06": "The 6 month visit is 150 to 240 days after the procedure, both included.",
            "EC03": "Energy applications per procedure are 12 to 64, both included."}[cid]
