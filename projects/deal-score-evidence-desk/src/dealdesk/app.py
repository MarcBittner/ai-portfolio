import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import backtest, crm, data, scoring

app = FastAPI(title="Deal score evidence desk")
STATIC = Path(__file__).parent / "static"
LOCK = threading.RLock()
MAX_LINES = 40
MAX_AUDIT = 500


class State:
    def __init__(self):
        self.deals = data.open_deals()
        self.scores = {}
        self.overrides = {}
        self.crm = crm.Crm()
        self.weights = dict(scoring.WEIGHTS)
        self.calibration = backtest.evaluate(self.weights)["calibration"]
        self.runs = 0
        self.health = None

    def nightly(self):
        self.runs += 1
        run = f"run-{self.runs}"
        skipped, errors, self.scores = [], [], {}
        for opp, deal in self.deals.items():
            if deal["org"] == "gov":
                skipped.append({"opp": opp, "why": "Government org: agents do not read or score it"})
                continue
            try:
                result = scoring.score_deal(deal, self.weights, self.calibration)
                self.scores[opp] = result
                self.crm.write("deal-score-agent", opp, {
                    "Deal_Score__c": result["score"], "Deal_Score_Reason__c": result["reason"],
                    "Risk_Adjusted_iACV__c": result["risk_adjusted_iacv"], "Score_Run_Id__c": run})
            except Exception as exc:  # noqa: BLE001
                errors.append({"opp": opp, "why": f"{type(exc).__name__}: bad value in the record, deal left unscored"})
                self.crm.log("deal-score-agent", "score failed", opp, type(exc).__name__)
        self.health = {"run": run, "scored": len(self.scores), "skipped": skipped, "errors": errors}


state = State()
state.nightly()


def row(opp):
    deal, result = state.deals[opp], state.scores[opp]
    override = state.overrides.get(opp)
    shown = override["score"] if override else result["score"]
    p = scoring.probability(shown, deal["stage"], state.calibration)
    return {"id": opp, "account": deal["account"], "owner": deal["owner"], "stage": deal["stage"],
            "amount": deal["amount"], "iacv": deal["iacv"], "forecast_category": deal["forecast_category"],
            "score": shown, "agent_score": result["score"], "overridden": bool(override),
            "probability": round(p, 2), "risk_adjusted_iacv": round(deal["iacv"] * p),
            "flag": "Commit at risk" if deal["forecast_category"] == "Commit" and p < 0.5 else ""}


def find(opp):
    if opp not in state.scores:
        raise HTTPException(404, "no scored deal with that id")
    if len(state.crm.audit) > MAX_AUDIT:
        raise HTTPException(429, "demo log is full, press Reset sample data")
    return state.deals[opp]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/forecast")
def forecast():
    with LOCK:
        rows = sorted((row(o) for o in state.scores), key=lambda r: -r["iacv"])
        commit = [r for r in rows if r["forecast_category"] == "Commit"]
        return {"rows": rows, "health": state.health, "totals": {
            "commit_iacv": sum(r["iacv"] for r in commit),
            "commit_risk_adjusted": sum(r["risk_adjusted_iacv"] for r in commit),
            "at_risk": sum(1 for r in rows if r["flag"])}}


def detail(opp):
    deal = state.deals[opp]
    return {"row": row(opp), "result": state.scores[opp], "calls": deal["calls"],
            "override": state.overrides.get(opp), "crm": state.crm.records.get(opp, {})}


@app.get("/api/deals/{opp}")
def get_deal(opp: str):
    with LOCK:
        find(opp)
        return detail(opp)


class Line(BaseModel):
    text: str = Field(min_length=5, max_length=300)


@app.post("/api/deals/{opp}/calls")
def add_line(opp: str, line: Line):
    with LOCK:
        deal = find(opp)
        if sum(len(c["lines"]) for c in deal["calls"]) >= MAX_LINES:
            raise HTTPException(429, "this deal has enough call lines, press Reset sample data")
        deal["calls"].append({"title": "Added in demo", "lines": [
            {"side": "buyer", "who": "Buyer", "text": line.text.strip()}]})
        deal["days_since_activity"] = 0
        state.nightly()
        return detail(opp)


class Override(BaseModel):
    score: int = Field(ge=0, le=100)
    reason: str = Field(min_length=10, max_length=200)
    name: str = Field(min_length=2, max_length=40)


@app.post("/api/deals/{opp}/override")
def override(opp: str, body: Override):
    with LOCK:
        find(opp)
        state.overrides[opp] = body.model_dump()
        state.crm.log(body.name, "override", opp,
                      f"{state.scores[opp]['score']} -> {body.score}: {body.reason}")
        return detail(opp)


class Write(BaseModel):
    field: str = Field(pattern="^(Stage|Amount|CloseDate|ForecastCategory)$")


@app.post("/api/deals/{opp}/try-write")
def try_write(opp: str, body: Write):
    with LOCK:
        find(opp)
        try:
            state.crm.write("deal-score-agent", opp, {body.field: "changed by agent"})
        except crm.Refused as exc:
            raise HTTPException(403, str(exc)) from exc


@app.post("/api/run")
def run_nightly():
    with LOCK:
        if len(state.crm.audit) > MAX_AUDIT:
            raise HTTPException(429, "demo log is full, press Reset sample data")
        state.nightly()
        return state.health


@app.get("/api/audit")
def audit():
    with LOCK:
        return {"intact": state.crm.verify(), "entries": state.crm.audit[-60:][::-1]}


@app.get("/api/backtest")
def get_backtest():
    with LOCK:
        return backtest.evaluate(state.weights)


@app.post("/api/backtest/tune")
def tune():
    with LOCK:
        return backtest.evaluate(backtest.tune())


class Weights(BaseModel):
    hygiene: float = Field(gt=0, le=1)
    qualification: float = Field(gt=0, le=1)
    conversation: float = Field(gt=0, le=1)
    technical: float = Field(gt=0, le=1)


@app.post("/api/weights")
def use_weights(body: Weights):
    with LOCK:
        state.weights = body.model_dump()
        state.calibration = backtest.evaluate(state.weights)["calibration"]
        state.crm.log("revops", "weights changed", "-", state.weights)
        state.nightly()
        return state.health


@app.post("/api/reset")
def reset():
    global state
    with LOCK:
        state = State()
        state.nightly()
        return {"ok": True}
