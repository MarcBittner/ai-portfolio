"""One record from three systems, proposed actions, approval policy and a hash-chained log. All data made up."""

import hashlib
import re
import sqlite3

FINANCE_OVER = 5000
ROLES = {"coordinator": "Coordinator", "finance": "Finance manager"}

# id, name, email domain, address
CRM = [
    ("C1", "Larkfield Dairy Co.", "larkfielddairy.example", "14 Creamery Rd"),
    ("C2", "Oxbow Print Works", "oxbowprint.example", "220 Mill St"),
    ("C3", "Juniper Veterinary Group", "junipervet.example", "8 Orchard Ave"),
    ("C4", "Fenwick Cold Storage", "fenwickcold.example", "900 Dock Way"),
    ("C5", "Harrow & Pike Furniture", "harrowpike.example", "51 Lathe Ln"),
]
# id, customer as typed, email, amount, state, days overdue, job
INVOICES = [
    ("INV-201", "OXBOW PRINT WORKS LLC", "ap@oxbowprint.example", 3150, "open", 34, "JOB-102"),
    ("INV-205", "Harrow and Pike", "books@harrowpike.example", 1280, "open", 21, "JOB-106"),
    ("INV-208", "Juniper Vet (front desk)", "juniperdesk@mail.example", 940, "open", 12, "JOB-103"),
    ("INV-209", "Fenwick Cold Storage Inc", "", 2600, "paid", 0, "JOB-107"),
]
# id, customer as typed, contact email, value, state, complaint, site address, work
JOBS = [
    ("JOB-101", "Larkfield Dairy", "ops@larkfielddairy.example", 7400, "done", "", "14 Creamery Rd", "Compressor replacement"),
    ("JOB-102", "Oxbow Print", "pat@oxbowprint.example", 3150, "done", "Unit still leaking after the visit", "220 Mill St", "Condensate repair"),
    ("JOB-103", "Juniper Veterinary Group", "", 940, "done", "", "8 Orchard Ave", "Filter and belt service"),
    ("JOB-104", "Fenwick Cold Storage", "night@fenwickcold.example", 4200, "open", "", "900 Dock Way", "Evaporator fan repair"),
    ("JOB-105", "Juniper Veterinary Group", "", 1850, "done", "", "8 Orchard Ave", "Thermostat retrofit"),
    ("JOB-106", "Harrow & Pike Furniture", "shop@harrowpike.example", 1280, "done", "", "77 Foundry Ct", "Dust collector service"),
    ("JOB-107", "Fenwick Cold Storage", "night@fenwickcold.example", 2600, "done", "", "900 Dock Way", "Door heater replacement"),
]


def norm(name):
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower().replace("&", " and ")).split()
    return " ".join(w for w in words if w not in {"co", "inc", "llc", "group"})


def match(name, email):
    domain = email.rpartition("@")[2]
    for cid, _, cdomain, _ in CRM:
        if domain == cdomain:
            return cid, "email domain"
    for cid, cname, _, _ in CRM:
        n, c = norm(name), norm(cname)
        if n == c or (len(n.split()) > 1 and c.startswith(n + " ")):
            return cid, "name"
    return None, ""


def load():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(
        "create table customer(id text primary key, name text, domain text, address text);"
        "create table invoice(id text primary key, typed text, email text, amount int, state text, overdue int, job text, customer text, how text);"
        "create table job(id text primary key, typed text, email text, value int, state text, complaint text, address text, work text, customer text, how text);"
    )
    db.executemany("insert into customer values(?,?,?,?)", CRM)
    db.executemany("insert into invoice values(?,?,?,?,?,?,?,?,?)", [(*r, *match(r[1], r[2])) for r in INVOICES])
    db.executemany("insert into job values(?,?,?,?,?,?,?,?,?,?)", [(*r, *match(r[1], r[2])) for r in JOBS])
    return db


def proposals(db):
    out = []

    def add(kind, ref, row, title, why, draft, write, amount=0):
        role = "finance" if amount > FINANCE_OVER else "coordinator"
        out.append({"id": f"{kind}-{ref}", "kind": kind, "customer": row["cid"], "name": row["name"], "title": title, "why": why,
                    "draft": draft, "write": write, "amount": amount, "needs": role, "status": "waiting"})

    for r in db.execute("select j.*, c.id cid, c.name from job j join customer c on c.id=j.customer "
                        "where j.state='done' and not exists(select 1 from invoice i where i.job=j.id) order by j.id"):
        add("invoice", r["id"], r, f"Draft a ${r['value']:,} invoice", f"{r['id']} ({r['work']}) is done and accounting has no invoice for it.",
            f"Invoice to {r['name']}: {r['work']}, ${r['value']:,}, due in 30 days.", f"Accounting: create draft invoice for {r['id']}", r["value"])
    for r in db.execute("select i.*, c.id cid, c.name, (select group_concat(complaint, '; ') from job j where j.customer=c.id and complaint<>'') complaint "
                        "from invoice i join customer c on c.id=i.customer where i.state='open' and i.overdue>0 order by i.id"):
        if r["complaint"]:
            add("hold", r["id"], r, "Hold the payment reminder", f"{r['id']} is {r['overdue']} days overdue, but the service desk has an open complaint: {r['complaint']}.",
                f"Note to the technician lead: call {r['name']} about \"{r['complaint']}\" before anyone asks for ${r['amount']:,}.",
                f"Accounting: pause reminders on {r['id']}; Service desk: open a callback")
        else:
            add("remind", r["id"], r, "Send a payment reminder", f"{r['id']} for ${r['amount']:,} is {r['overdue']} days overdue and no complaint is open.",
                f"Hello {r['name']}, invoice {r['id']} for ${r['amount']:,} was due {r['overdue']} days ago. Could you tell us when to expect it?",
                f"Email: queue reminder for {r['id']}")
    for r in db.execute("select j.id, j.address site, c.id cid, c.name, c.address from job j join customer c on c.id=j.customer where j.address<>c.address order by j.id"):
        add("address", r["id"], r, "Correct the address in the CRM", f"CRM says {r['address']}; the latest job {r['id']} was done at {r['site']}.",
            f"Change {r['name']} from {r['address']} to {r['site']}.", f"CRM: set address to {r['site']}")
    return out


def entry(log, ok, who, text):
    prev = log[-1]["hash"] if log else ""
    n = len(log) + 1
    log.append({"n": n, "ok": ok, "who": who, "text": text, "hash": seal(prev, n, ok, who, text)})


def seal(prev, n, ok, who, text):
    return hashlib.sha256(f"{prev}|{n}|{ok}|{who}|{text}".encode()).hexdigest()[:12]


def chain_ok(log):
    prev = ""
    for e in log:
        if e["hash"] != seal(prev, e["n"], e["ok"], e["who"], e["text"]):
            return False
        prev = e["hash"]
    return True


def replay(ops):
    """State is rebuilt from the visitor's own list of steps, so the server keeps nothing."""
    db, log, writes, seen, decided = load(), [], [], set(), {}
    for op in ops:
        op = {k: str(v)[:60] for k, v in op.items()}
        kind, role = op.get("op"), op.get("role")
        if kind == "event":
            eid, job = op.get("id", ""), op.get("job", "")
            row = db.execute("select state from job where id=?", (job,)).fetchone()
            if not eid or row is None:
                entry(log, False, "Service desk webhook", "Refused: id and a known job are required")
            elif eid in seen:
                entry(log, False, "Service desk webhook", f"Ignored: event {eid} was already applied")
            else:
                seen.add(eid)
                db.execute("update job set state='done' where id=?", (job,))
                entry(log, True, "Service desk webhook", f"Event {eid}: {job} is done")
            continue
        if role not in ROLES:
            entry(log, False, "Unknown", "Refused: role must be coordinator or finance")
            continue
        who = ROLES[role]
        if kind == "link":
            rec, cid = op.get("record", ""), op.get("customer", "")
            known = db.execute("select 1 from customer where id=?", (cid,)).fetchone()
            if known and db.execute("update invoice set customer=?, how='linked by a person' where id=? and customer is null", (cid, rec)).rowcount:
                entry(log, True, who, f"Linked {rec} to customer {cid}")
            else:
                entry(log, False, who, "Refused: record must be unmatched and customer must exist")
            continue
        if kind not in ("approve", "reject"):
            entry(log, False, who, "Refused: op must be approve, reject, link or event")
            continue
        aid = op.get("action", "")
        a = next((p for p in proposals(db) if p["id"] == aid), None)
        if a is None:
            entry(log, False, who, "Refused: action is not open")
        elif aid in decided:
            entry(log, False, who, f"Ignored: {aid} was already decided, nothing written")
        elif kind == "approve" and a["needs"] == "finance" and role != "finance":
            entry(log, False, who, f"Refused: {aid} is over ${FINANCE_OVER:,} and needs the finance manager")
        else:
            decided[aid] = "done" if kind == "approve" else "rejected"
            if kind == "approve":
                writes.append({"key": aid, "text": a["write"]})
            entry(log, True, who, f"{'Approved' if kind == 'approve' else 'Rejected'} {aid} for {a['name']}")
    actions = [{**a, "status": decided.get(a["id"], "waiting")} for a in proposals(db)]
    done = [a for a in actions if a["status"] == "done"]
    customers = []
    for c in db.execute("select * from customer order by id"):
        records = [{"system": "CRM", "id": c["id"], "typed": c["name"], "how": "system of record"}]
        for system, table in (("Accounting", "invoice"), ("Service desk", "job")):
            records += [{"system": system, "id": r["id"], "typed": r["typed"], "how": r["how"]}
                        for r in db.execute(f"select id, typed, how from {table} where customer=? order by id", (c["id"],))]
        customers.append({"id": c["id"], "name": c["name"], "records": records})
    unmatched = [dict(r) for r in db.execute("select id, typed, email, amount from invoice where customer is null order by id")]
    open_jobs = [dict(r) for r in db.execute("select id, typed, work, value from job where state='open' order by id")]
    return {"customers": customers, "unmatched": unmatched, "open_jobs": open_jobs, "actions": actions, "writes": writes, "audit": log,
            "chain_ok": chain_ok(log), "finance_over": FINANCE_OVER,
            "impact": {"decided": len(decided), "waiting": sum(a["status"] == "waiting" for a in actions),
                       "invoiced": sum(a["amount"] for a in done if a["kind"] == "invoice"),
                       "held": sum(a["kind"] == "hold" for a in done)}}
