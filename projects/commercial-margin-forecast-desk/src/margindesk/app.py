import sqlite3
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, models

STATIC = Path(__file__).parent / "static"


class Review(BaseModel):
    decision: str = Field(pattern="^(accept|override)$")
    reason: str = Field(default="", max_length=200)


class Confirm(BaseModel):
    amount: int = Field(ge=0, le=100_000_000)


class Desk:
    def __init__(self) -> None:
        self.quotes, self.r2 = models.score_quotes(data.quotes())
        self.demand = data.demand()
        self.forecasts = {f: models.forecast(self.demand[f]) for f in data.FAMILIES}
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE TABLE invoice_lines (month TEXT, channel TEXT, kind TEXT, amount REAL)")
        self.db.executemany("INSERT INTO invoice_lines VALUES (?, ?, ?, ?)", data.invoice_lines())
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        keys = ["id", "name", "team", "value", "cost", "confidence", "stage", "realized", "confirmed"]
        self.initiatives = {row[0]: dict(zip(keys, row)) for row in data.INITIATIVES}
        self.reviews: dict[str, dict] = {}
        self.legacy_sql = data.LEGACY_REPORT_SQL
        self.retired = False

    def pricing(self) -> dict:
        q = self.quotes
        flagged = q[q["flagged"]].sort_values("leak", ascending=False)
        cols = ["id", "account", "family", "channel", "segment", "units", "discount", "expected", "leak"]
        groups = q.groupby(["channel", "segment"])[["revenue", "margin", "leak"]].sum().reset_index()
        groups["margin_pct"] = groups["margin"] / groups["revenue"]
        overridden = {k for k, v in self.reviews.items() if v["decision"] == "override"}
        open_leak = float(flagged[~flagged["id"].isin(overridden)]["leak"].sum())
        lines = flagged[cols].head(12).to_dict("records")
        for line in lines:
            line["review"] = self.reviews.get(line["id"])
        return {
            "quotes": len(q), "flagged": len(flagged), "leak": open_leak, "r2": self.r2,
            "revenue": float(q["revenue"].sum()), "margin": float(q["margin"].sum()),
            "groups": groups.to_dict("records"), "lines": lines,
        }

    def portfolio(self) -> dict:
        rows = []
        for item in self.initiatives.values():
            score = (item["value"] * item["confidence"] - item["cost"]) / item["cost"]
            rows.append({**item, "return": score})
        rows.sort(key=lambda r: r["return"], reverse=True)
        return {
            "rows": rows,
            "confirmed": sum(r["realized"] for r in rows if r["confirmed"]),
            "claimed": sum(r["realized"] for r in rows if not r["confirmed"]),
        }

    def reconcile(self) -> dict:
        old = {(m, c): v for m, c, v in self.db.execute(self.legacy_sql)}
        new = {(m, c): v for m, c, v in self.db.execute(data.PLATFORM_SQL)}
        rows = [
            {"month": m, "channel": c, "legacy": old.get((m, c), 0), "platform": v, "difference": old.get((m, c), 0) - v}
            for (m, c), v in sorted(new.items())
        ]
        return {
            "rows": rows,
            "matches": all(abs(r["difference"]) < 0.01 for r in rows),
            "legacy_sql": self.legacy_sql,
            "platform_sql": data.PLATFORM_SQL,
            "retired": self.retired,
        }


desk = Desk()
app = FastAPI(title="Commercial margin and forecast desk")


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/pricing")
def pricing() -> dict:
    return desk.pricing()


@app.post("/api/quotes/{quote_id}/review")
def review(quote_id: str, body: Review) -> dict:
    q = desk.quotes
    if quote_id not in set(q[q["flagged"]]["id"]):
        raise HTTPException(404, "No flagged quote with that id")
    if body.decision == "override" and not body.reason.strip():
        raise HTTPException(422, "An override needs a reason")
    with desk.lock:
        desk.reviews[quote_id] = body.model_dump()
    return desk.pricing()


@app.get("/api/forecast/{family}")
def family_forecast(family: str, price_change: float = 0.0, elasticity: float = -1.2) -> dict:
    if family not in data.FAMILIES:
        raise HTTPException(404, "Unknown product family")
    if not -0.2 <= price_change <= 0.2 or not -4 <= elasticity <= 0:
        raise HTTPException(422, "Price change must be within 20% and elasticity between -4 and 0")
    result = desk.forecasts[family]
    # The demand history is in thousands of units.
    units = sum(v for _, v in result["forecast"]) * 1000
    list_price, cost = data.FAMILIES[family]
    return {**result, "scenario": models.scenario(units, list_price * 0.88, cost, price_change, elasticity)}


@app.get("/api/portfolio")
def portfolio() -> dict:
    return desk.portfolio()


@app.post("/api/portfolio/{item_id}/confirm")
def confirm(item_id: str, body: Confirm) -> dict:
    with desk.lock:
        item = desk.initiatives.get(item_id)
        if not item:
            raise HTTPException(404, "Unknown initiative")
        if item["stage"] != "Live":
            raise HTTPException(409, "Only a live initiative can have a confirmed benefit")
        item.update(realized=body.amount, confirmed=True)
    return desk.portfolio()


@app.get("/api/migration")
def migration() -> dict:
    return desk.reconcile()


@app.post("/api/migration/include-credits")
def include_credits() -> dict:
    with desk.lock:
        desk.legacy_sql = data.PLATFORM_SQL
    return desk.reconcile()


@app.post("/api/migration/retire")
def retire() -> dict:
    with desk.lock:
        if not desk.reconcile()["matches"]:
            raise HTTPException(409, "The two reports still disagree")
        desk.retired = True
    return desk.reconcile()


@app.post("/api/reset")
def reset() -> dict:
    with desk.lock:
        desk.reset()
    return {"status": "reset"}
