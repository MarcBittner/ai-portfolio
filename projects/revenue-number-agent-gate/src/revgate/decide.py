"""Decides which agents may use the revenue number today, and which of their writes are proved."""
import calendar
import threading
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

import duckdb
from pydantic import BaseModel, Field

from . import inputs
from .inputs import HERE, PAIRS, InputError

TEXT = Field(max_length=300_000)
OURS = "Data layer"
# One question at a time. Large tables from many visitors at once would need more memory than the container has.
_turn = threading.Lock()
# id: (what is wrong, who must act)
CAUSES = {
    "layer_period": ("Yearly price read as a monthly price", "ours"),
    "layer_currency": ("Other currencies added up as dollars", "ours"),
    "ended": ("Ended in one system, running in the other", "crm"),
    "start_date": ("Start date differs", "crm"),
    "currency": ("Currency differs", "crm"),
    "period": ("Monthly in one system, yearly in the other", "crm"),
    "price": ("Price differs", "crm"),
    "seats": ("Number of seats differs", "crm"),
    "twice_in_crm": ("One firm, two CRM accounts", "crm"),
    "not_in_crm": ("Billed, but not in the CRM", "crm"),
    "not_billed": ("Sold, but never billed", "billing"),
    "old_rate": ("Booked at the previous month's exchange rate", "ledger"),
    "not_converted": ("Booked without converting the currency", "ledger"),
    "whole_year": ("Whole year booked in one month", "ledger"),
    "booked_twice": ("Booked twice", "ledger"),
    "nothing_booked": ("Billed, but not booked", "ledger"),
    "ended_still_booked": ("Ended, but still booked", "ledger"),
    "unexplained": ("No known mistake gives the booked amount", "ledger"),
    "after_month": ("Started or ended after the booked month", "nobody"),
    "within": ("Small differences within the tolerance", "nobody"),
}
GUESS = {"old_rate": "the previous month's rate", "not_converted": "not converted", "whole_year": "the whole year at once",
         "booked_twice": "booked twice", "nothing_booked": "nothing booked", "ended_still_booked": "still booked after the end"}
TYPES = {
    "crm": "account_id text, billing_id text, firm text, status text, seats integer, price decimal(18,6), period text, "
           "currency text, start_date date, end_date date",
    "billing": "billing_id text, firm text, status text, seats integer, price decimal(18,6), period text, currency text, "
               "start_date date, end_date date",
    "ledger": "billing_id text, month text, amount_usd decimal(18,2)",
    "rates": "currency text, usd double, usd_last_month double",
}


class Write(BaseModel):
    system: str = Field(max_length=20)
    id: str = Field(max_length=120)
    field: str = Field(max_length=40)
    value: str = Field(max_length=120)
    why: str = Field(default="", max_length=400)


class Order(BaseModel):
    crm: str = TEXT
    billing: str = TEXT
    ledger: str = TEXT
    rates: str = TEXT
    notices: str = TEXT
    loads: str = Field(max_length=2_000)
    contracts: str = Field(max_length=20_000)
    now: str = Field(max_length=40)
    reads: list[str] = Field(default_factory=list, max_length=4)
    writes: list[Write] = Field(default_factory=list, max_length=200)


class Books:
    """The tables of one order, read once. Writes are laid over a copy, so they can be tried."""

    def __init__(self, order: Order):
        self.now: datetime = inputs.moment(order.now)
        self.rules = inputs.contracts(order.contracts)
        self.reads = order.reads
        self.tables = {name: inputs.table(name, getattr(order, name)) for name in inputs.COLUMNS}
        known = {r["currency"] for r in self.tables["rates"]}
        for name in ("crm", "billing"):
            for r in self.tables[name]:
                if r["currency"] not in known:
                    raise InputError(f"There is no exchange rate for {r['currency'] or 'an empty currency'} ({name}, {r['firm']}).")
        self.loaded = {r["system"]: r["loaded_at"] for r in self.tables["loads"]}
        # The ledger can hold several months. Only the last one is compared.
        self.month = max((r["month"] for r in self.tables["ledger"]),
                         default=(self.now.date().replace(day=1) - timedelta(days=1)).isoformat()[:7])
        year, month = int(self.month[:4]), int(self.month[5:])
        self.month_end = min(date(year, month, calendar.monthrange(year, month)[1]), self.now.date())
        for system in inputs.SYSTEMS:
            if system not in self.loaded:
                raise InputError(f"The table loads has no line for {system}.")

    def late(self, system: str) -> str:
        hours = int((self.now - self.loaded[system]).total_seconds() // 3600)
        if hours < 0:
            return f"the {system} load is dated after today"
        limit = self.rules["contracts"][system]["fresh_hours"]
        return f"the {system} load is {hours} hours old, and its contract allows {limit}" if hours > limit else ""

    def stopped(self, system: str) -> str:
        if self.rules["contracts"][system]["signed"] is None:
            return f"the contract for {system} is not signed"
        return self.late(system)

    def owner(self, who: str) -> str:
        return {"ours": OURS, "nobody": "Nobody"}.get(who) or self.rules["contracts"][who]["owner"]

    def crm_with(self, writes: list[Write]) -> list[dict]:
        rows = [dict(r) for r in self.tables["crm"]]
        by_id = {r["account_id"]: r for r in rows}
        for w in writes:
            by_id[w.id][w.field] = inputs.READ.get(w.field, str)(w.value.strip())
        return rows


def _query(books: Books, crm: list[dict]) -> tuple[list[dict], list[dict]]:
    con = duckdb.connect(config={"threads": 1, "memory_limit": "96MB", "enable_external_access": False})
    try:
        for name, types in TYPES.items():
            rows = crm if name == "crm" else books.tables[name]
            con.execute(f"create table {name} ({types})")
            columns = [c.split()[0] for c in types.replace("(18,6)", "").replace("(18,2)", "").split(", ")]
            if rows:
                con.execute(f"insert into {name} select {', '.join(f'unnest(${c})' for c in columns)}",
                            {c: [str(r[c]) if isinstance(r[c], Decimal | date) else r[c] for r in rows] for c in columns})
        today = books.now.date()

        def run(file: str, **values) -> list[dict]:
            cursor = con.execute((HERE / "sql" / file).read_text(), values)
            heads = [d[0] for d in cursor.description]
            return [dict(zip(heads, row, strict=True)) for row in cursor.fetchall()]

        return (run("bridge.sql", today=today, read_period="period" in books.reads, read_currency="currency" in books.reads),
                run("ledger.sql", today=today, month=books.month, month_end=books.month_end, tolerance=books.rules["tolerance"]))
    finally:
        con.close()


def _shown(row: dict | None, fields: list[str]) -> dict:
    return {f: "" if row[f] is None else format(row[f], ".2f") if f == "price" else str(row[f]) for f in fields} if row else {}


def _firm(id_: str, firm: str, amount: Decimal, note: str, account: dict | None, bill: dict | None) -> dict:
    return {"id": id_, "firm": firm, "amount": float(amount), "note": note,
            "crm": _shown(account, inputs.SUBSCRIPTION), "billing": _shown(bill, inputs.SUBSCRIPTION)}


def _booked(books: Books, r: dict) -> str:
    return f"For {books.month}, billing says ${r['due']:,.2f} and the ledger has ${r['booked']:,.2f}."


def _reconcile(books: Books, crm: list[dict]) -> dict:
    steps, ledger = _query(books, crm)
    accounts = {r["account_id"]: r for r in crm}
    bills = {r["billing_id"]: r for r in books.tables["billing"]}
    pairs = defaultdict(list)
    for s in steps:
        pairs[s["key"]].append(s)
    found, wrong, universe = defaultdict(list), {"crm": defaultdict(set), "ledger": defaultdict(set)}, {}
    total = {"crm": Decimal(0), "billing": Decimal(0), "ledger": sum((r["booked"] for r in ledger), Decimal(0))}

    def add(cause: str, leg: str, firm_key: str, id_: str, firm: str, amount: Decimal, note: str = "") -> None:
        wrong[leg][firm_key].add(cause)
        found[cause].append(_firm(id_, firm, amount, note, accounts.get(id_), bills.get(firm_key)))

    for key, line in pairs.items():
        first, last = line[0], line[-1]
        account = accounts.get(first["account_id"])
        link = account["billing_id"] if first["copy"] else key
        total["crm"] += first["mrr"]
        total["billing"] += last["mrr"]
        if not (first["live"] or last["live"]):
            continue
        universe[link] = first["firm"] if not first["copy"] else universe.get(link, first["firm"])
        move = last["mrr"] - first["mrr"]
        if first["copy"]:
            add("twice_in_crm", "crm", link, first["account_id"], first["firm"], move, f"Shares {link} with another account.")
        elif not first["in_crm"]:
            add("not_in_crm", "crm", link, key, first["firm"], move)
        elif not first["in_billing"]:
            add("not_billed", "crm", link, first["account_id"], first["firm"], move)
        else:
            for s in line[1:]:
                # When billing has ended the firm, its other fields no longer matter.
                if s["differs"] and (last["live"] or s["cause"] == "ended" or s["change"]):
                    add(s["cause"], "crm", link, first["account_id"], first["firm"], s["change"])
                elif s["change"]:
                    # Each step changes one field, so an amount that moves without a difference is a fault in the SQL.
                    raise AssertionError(f"{key}: {s['cause']} moved the amount without a difference")
    for r in ledger:
        firm = r["firm"] or "Not in billing"
        if r["agrees"]:
            if r["gap"]:
                # Nobody's mistake, so no agent loses the firm. The amount still belongs in the sum.
                cause = "within" if r["live"] == r["live_today"] else "after_month"
                found[cause].append(_firm(r["billing_id"], firm, r["gap"], _booked(books, r), None, bills.get(r["billing_id"])))
            continue
        universe.setdefault(r["billing_id"], firm)
        amount, note = r["gap"], _booked(books, r)
        if len(r["mistakes"]) == 1:
            parts = r["mistakes"][0].split("+")
            extra = f" Two mistakes together: {' and '.join(GUESS[p] for p in parts)}." if len(parts) > 1 else ""
            add(parts[0], "ledger", r["billing_id"], r["billing_id"], firm, amount, note + extra)
        else:
            fits = " It could be " + " or ".join(" and ".join(GUESS[p] for p in m.split("+")) for m in r["mistakes"]) + "." \
                if r["mistakes"] else ""
            add("unexplained", "ledger", r["billing_id"], r["billing_id"], firm, amount, note + fits)
    return {"found": found, "wrong": wrong, "universe": universe, "total": total}


def _notice(books: Books, cause: str, firm_id: str, who: str) -> dict:
    sent = max((n["sent_on"] for n in books.tables["notices"] if n["firm_id"] == firm_id and n["cause"] == cause), default=None)
    if sent is None or who in ("ours", "nobody"):
        return {"sent": None, "days": None, "escalate": False}
    days = (books.now.date() - sent).days
    return {"sent": sent.isoformat(), "days": days, "escalate": days > books.rules["contracts"][who]["fix_days"]}


def _agents(books: Books, state: dict) -> list[dict]:
    out = []
    total = state["total"]["billing"]
    unexplained = sum(abs(f["amount"]) for f in state["found"].get("unexplained", []))
    for a in books.rules["agents"]:
        needs = [PAIRS[n] for n in a["needs"]]
        stops = [why for s in dict.fromkeys(s for pair in needs for s in pair) if (why := books.stopped(s))]
        base = {"name": a["name"], "does": a["does"], "needs": a["needs"], "ready": None, "held": None, "held_firms": []}
        if stops:
            out.append({**base, "verdict": "stop", "why": _sentence("; ".join(stops))})
            continue
        legs = [pair[0] if pair[0] == "crm" else "ledger" for pair in needs]
        if a["limit"] is not None:
            share = 100 * unexplained / float(total) if total else 0.0 if not unexplained else 100.0
            ok = share <= a["limit"]
            out.append({**base, "verdict": "run" if ok else "stop", "why":
                        f"${unexplained:,.2f} of ${total:,.2f} is not explained. That is {share:.2f}%, and {a['limit']}% is allowed."})
            continue
        held = [k for k in state["universe"] if any(state["wrong"][leg].get(k) for leg in legs)]
        ready = len(state["universe"]) - len(held)
        verdict = "run" if not held else "partly" if ready else "stop"
        why = "Each firm agrees." if not held else "The held firms differ between the systems this agent reads."
        out.append({**base, "verdict": verdict, "why": why, "ready": ready, "held": len(held),
                    "held_firms": sorted(state["universe"][k] for k in held)})
    return out


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:] + "."


def decide(order: Order) -> dict:
    with _turn:
        return _decide(order)


def _decide(order: Order) -> dict:
    books = Books(order)
    # These went through earlier. A load that turns late stops new writes, but it does not take these back.
    verdicts = _judge(books, order.writes, done=True)
    written = [w for w, v in zip(order.writes, verdicts, strict=True) if v["ok"]]
    state = _reconcile(books, books.crm_with(written))
    causes = []
    for cause, (title, who) in CAUSES.items():
        firms = state["found"].get(cause)
        if not firms:
            continue
        rows = [{**f, **_notice(books, cause, f["id"], who)} for f in sorted(firms, key=lambda f: -abs(f["amount"]))]
        causes.append({
            "id": cause, "title": title, "leg": "ledger" if who in ("ledger", "nobody") else "crm", "who": who, "owner": books.owner(who),
            "fix_days": None if who in ("ours", "nobody") else books.rules["contracts"][who]["fix_days"],
            "amount": float(sum(Decimal(str(f["amount"])) for f in firms)), "firms": rows})
    wrong = sum(1 for k in state["universe"] if state["wrong"]["crm"].get(k))
    return {
        "totals": {k: float(v) for k, v in state["total"].items()},
        "firms": {"all": len(state["universe"]), "agree": len(state["universe"]) - wrong, "wrong": wrong},
        "booked_month": books.month,
        "causes": causes,
        "agents": _agents(books, state),
        "loads": [{"system": s, "loaded_at": books.loaded[s].strftime("%Y-%m-%d %H:%M"), "problem": books.stopped(s),
                   "owner": books.owner(s)} for s in inputs.SYSTEMS],
        "written": [w.model_dump() for w in written],
    }


def _same(a, b: str, field: str) -> bool:
    if a is None:
        return b.strip() == ""
    try:
        return inputs.READ.get(field, str)(b.strip()) == a
    except ValueError:
        return False


def _alone(books: Books, w: Write, done: bool) -> str:
    """Why this write is refused before it is tried, or an empty text."""
    keys = {"crm": "account_id", "billing": "billing_id", "ledger": "booking_id"}
    if w.system not in keys:
        return f"There is no system {w.system}."
    if w.field not in inputs.COLUMNS[w.system]:
        return f"The {w.system} has no field {w.field}."
    row = next((r for r in books.tables[w.system] if r[keys[w.system]] == w.id), None)
    if row is None:
        return f"The {w.system} has no record {w.id}."
    record = books.rules["record"].get(w.field)
    if record == w.system:
        return f"The {w.system} decides this field. Only its owner, {books.owner(w.system)}, may change it."
    if w.field not in books.rules["may"].get(w.system, []) or w.system != "crm":
        return f"The contracts say an agent may not write {w.field} in the {w.system}."
    if record != "billing":
        return f"No other system decides {w.field}, so nothing proves this value."
    if w.field not in inputs.COLUMNS["billing"]:
        return f"Billing does not hold {w.field}, so nothing proves this value."
    for system in ("crm", "billing"):
        if not done and (why := books.stopped(system)):
            return _sentence(why)
    bill = next((b for b in books.tables["billing"] if b["billing_id"] == row["billing_id"]), None)
    if bill is None:
        return "Billing has no record for this account, so nothing proves this value."
    if min(r["account_id"] for r in books.tables["crm"] if r["billing_id"] == row["billing_id"]) != w.id:
        return "Two CRM accounts share this billing record. A person must say which one stays."
    if not _same(bill[w.field], w.value, w.field):
        said = _shown(bill, [w.field])[w.field]
        return f"The value is not proved: billing says {said or 'nothing'}."
    return ""


def _judge(books: Books, writes: list[Write], done: bool = False) -> list[dict]:
    """Each write alone first. Then all writes for one firm are tried on a copy, and the firm must agree afterwards."""
    reasons = [_alone(books, w, done) for w in writes]
    seen = set()
    for i, w in enumerate(writes):
        if not reasons[i] and (w.id, w.field) in seen:
            reasons[i] = "The same field is written twice."
        seen.add((w.id, w.field))
    left = [w for w, r in zip(writes, reasons, strict=True) if not r]
    if left:
        after = _reconcile(books, books.crm_with(left))
        still = {f["id"]: CAUSES[c][0].lower() for c, firms in after["found"].items()
                 if CAUSES[c][1] not in ("ledger", "nobody") for f in firms}
        reasons = [r or (f"The firm would still differ: {still[w.id]}." if w.id in still else "")
                   for w, r in zip(writes, reasons, strict=True)]
    bills = {b["billing_id"]: b["firm"] for b in books.tables["billing"]}
    names = {**bills, **{r["account_id"]: r["firm"] for r in books.tables["crm"]},
             **{b["booking_id"]: bills.get(b["billing_id"], "") for b in books.tables["ledger"]}}
    proved = "Billing decides this field and says the same. The firm agrees afterwards."
    return [{**w.model_dump(), "firm": names.get(w.id, ""), "ok": not r, "reason": r or proved}
            for w, r in zip(writes, reasons, strict=True)]


def judge(order: Order, writes: list) -> list[dict]:
    with _turn:
        return _judge(Books(order), [w if isinstance(w, Write) else Write(**w) for w in writes])
