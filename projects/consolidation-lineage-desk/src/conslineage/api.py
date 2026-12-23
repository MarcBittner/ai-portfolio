import os
from decimal import Decimal
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import data, db, ledger

app = FastAPI(title="Consolidation lineage desk")
WEB = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))

Books = Literal["all", "US", "UK", "DE"]
INTERCOMPANY = [data.INTERCOMPANY_IN, data.INTERCOMPANY_OUT]


class SyncRequest(BaseModel):
    method: Literal["agent", "reviewed"]


def money(value) -> str:
    return f"{value:.2f}"


@app.get("/health")
def health() -> dict:
    with db.connect() as c:
        c.execute("SELECT 1 FROM rollup LIMIT 1")
    return {"status": "ok"}


@app.get("/api/report")
def report(books: Books = "all") -> dict:
    with db.connect() as c:
        totals = ledger.stored(c)
    consolidated = books == "all"

    def cell(account: str, month: str) -> Decimal:
        return sum((v for (e, m, a), v in totals.items()
                    if a == account and m == month and (consolidated or e == books)), Decimal(0))

    def lines(accounts: list[str]) -> list[dict]:
        return [{"label": a, "account": a, "values": [money(cell(a, m)) for m in data.MONTHS]} for a in accounts]

    def total(label: str, plus: list[str], minus: list[str]) -> dict:
        return {"label": label, "account": None, "values": [
            money(sum((cell(a, m) for a in plus), Decimal(0)) - sum((cell(a, m) for a in minus), Decimal(0)))
            for m in data.MONTHS]}

    income = list(data.INCOME)
    costs = list(data.COST_OF_SALES)
    overheads = list(data.OVERHEADS)
    if not consolidated:
        # A single company's own books keep its intercompany fees.
        income.append(data.INTERCOMPANY_IN)
        overheads.append(data.INTERCOMPANY_OUT)
        income = [a for a in income if any(cell(a, m) for m in data.MONTHS)]
        overheads = [a for a in overheads if any(cell(a, m) for m in data.MONTHS)]
    rows = [*lines(income), *lines(costs), total("Gross profit", income, costs), *lines(overheads),
            total("Operating profit", income, costs + overheads)]
    eliminated = [money(cell(data.INTERCOMPANY_IN, m)) for m in data.MONTHS] if consolidated else None
    return {"months": [{"id": m, "name": ledger.month_name(m)} for m in data.MONTHS], "rows": rows,
            "eliminated": eliminated}


@app.get("/api/lineage")
def lineage(month: str, account: str, books: Books = "all") -> dict:
    if month not in data.MONTHS or (books == "all" and account in INTERCOMPANY):
        raise HTTPException(404, "No such line")
    with db.connect() as c:
        rows = c.execute(
            f"SELECT * FROM ({ledger.LINES}) x WHERE month = %s AND account = %s AND (%s = 'all' OR entity = %s) "
            "ORDER BY entity, booked, id", (month, account, books, books)).fetchall()
        cell = sum((v for (e, m, a), v in ledger.stored(c).items()
                    if m == month and a == account and (books == "all" or e == books)), Decimal(0))
    total = sum((r["usd"] for r in rows), Decimal(0))
    return {
        "lines": [{"id": r["id"], "company": data.ENTITIES[r["entity"]][0], "date": r["booked"].isoformat(),
                   "memo": r["memo"], "amount": money(r["amount"]), "currency": r["currency"],
                   "rate": str(r["rate"]), "usd": money(r["usd"])} for r in rows],
        "total": money(total), "cell": money(cell), "ties": total == cell,
    }


def describe(p: dict) -> str:
    if p["kind"] == "recoded":
        return f"moved from {p['old_account']}"
    if p["kind"] == "amended":
        return f"was {p['old_amount']:,.2f}"
    return p["kind"]


def status(c) -> dict:
    pending = c.execute(
        "SELECT p.*, t.account AS old_account, t.amount AS old_amount FROM pending_change p "
        "LEFT JOIN txn t ON t.id = p.txn_id ORDER BY p.seq").fetchall()
    return {
        "pending": [{"kind": describe(p), "id": p["txn_id"], "company": data.ENTITIES[p["entity"]][0],
                     "account": p["account"], "memo": p["memo"], "amount": money(p["amount"]),
                     "currency": p["currency"]} for p in pending],
        "history": c.execute("SELECT method, published, summary FROM sync_run ORDER BY id DESC LIMIT 5").fetchall(),
    }


@app.get("/api/sync")
def sync_status() -> dict:
    with db.connect() as c:
        return {**status(c), "checks": ledger.checks(c)}


@app.post("/api/sync")
def run_sync(body: SyncRequest) -> dict:
    try:
        with db.connect() as c:
            result = ledger.sync(c, body.method)
            return {**result, **status(c)}
    except ledger.AlreadyApplied:
        raise HTTPException(409, "These changes are already in. Press Reset sample data to run them again.") from None


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"status": "reset"}


if WEB.is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
