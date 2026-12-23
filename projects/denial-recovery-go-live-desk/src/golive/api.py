"""REST API over one shared, in-memory sample book of customers."""

import os
import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, rules, x12

app = FastAPI(title="Denial recovery go-live desk")
WEB = Path(os.environ.get("WEB_DIR", Path(__file__).resolve().parents[2] / "web"))
LOCK = threading.Lock()


def fresh() -> dict:
    return {"accounts": {a["key"]: a for a in data.accounts()}, "match_bar": 98.0,
            "strip_zeros": False, "drop_prefix": False, "complete_export": False}


STATE = fresh()


class MatchRules(BaseModel):
    strip_zeros: bool = False
    drop_prefix: bool = False


class Playbook(BaseModel):
    match_bar: float = Field(ge=50, le=100)


def _claim_match() -> dict:
    result = x12.match(x12.parse_835(data.remit_835()), x12.parse_pm_export(data.pm_export(STATE["complete_export"])),
                       STATE["strip_zeros"], STATE["drop_prefix"])
    STATE["accounts"]["northgate"]["match"] = result["rate"]
    return result


def _rows() -> list[dict]:
    _claim_match()
    return [rules.assess(a, STATE["match_bar"]) for a in STATE["accounts"].values()]


def _account(key: str) -> dict:
    if key not in STATE["accounts"]:
        raise HTTPException(404, "No such customer")
    return STATE["accounts"][key]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/app.js")
def script():
    return FileResponse(WEB / "app.js", media_type="text/javascript")


@app.get("/api/book")
def book():
    with LOCK:
        rows = _rows()
        order = {"bad": 0, "warn": 1, "good": 2}
        rows.sort(key=lambda r: (order[r["status"]], not r["strategic"], r["name"]))
        return {"accounts": rows, "names": data.ADS, "match_bar": STATE["match_bar"]}


@app.get("/api/claims")
def claims():
    with LOCK:
        return {**_claim_match(), "strip_zeros": STATE["strip_zeros"], "drop_prefix": STATE["drop_prefix"],
                "remit_sample": "\n".join(data.remit_835().splitlines()[:10]),
                "export_sample": "\n".join(data.pm_export(STATE["complete_export"]).splitlines()[:8]),
                "requested": any(r["id"] == "ng-missing" for r in STATE["accounts"]["northgate"]["requests"])}


@app.post("/api/claims/match")
def run_match(body: MatchRules):
    with LOCK:
        STATE.update(body.model_dump())
        return _claim_match()


@app.post("/api/claims/request-missing")
def request_missing():
    with LOCK:
        result = _claim_match()
        requests = STATE["accounts"]["northgate"]["requests"]
        if not result["unmatched"] or any(r["id"] == "ng-missing" for r in requests):
            raise HTTPException(409, "Nothing new to ask for")
        ids = ", ".join(c["claim_id"] for c in result["unmatched"])
        requests.append({"id": "ng-missing", "text": f"Export rows for claims {ids}", "who": "Client IT",
                         "received": False})
        message = (f"Hello, the remittance files show {len(result['unmatched'])} claims that are not in the claims "
                   f"export we received: {ids}. Could you send those rows in the same format? "
                   "We cannot start appeals on them until we have them.")
        return {"message": message}


@app.post("/api/accounts/{key}/requests/{request_id}/receive")
def receive(key: str, request_id: str):
    with LOCK:
        account = _account(key)
        item = next((r for r in account["requests"] if r["id"] == request_id), None)
        if item is None:
            raise HTTPException(404, "No such request")
        item["received"] = True
        if request_id == "ng-missing":
            STATE["complete_export"] = True
        if request_id == "ng-train":
            account["trained"] = True
        return rules.assess(account, STATE["match_bar"])


@app.post("/api/playbook")
def playbook(body: Playbook):
    with LOCK:
        STATE["match_bar"] = body.match_bar
        return {"match_bar": body.match_bar}


@app.get("/api/team")
def team(pay_on: str = "go_lives", new_rollouts: int = 0):
    if pay_on not in ("go_lives", "outcomes") or not 0 <= new_rollouts <= 100:
        raise HTTPException(422, "pay_on is go_lives or outcomes; new_rollouts is 0 to 100")
    with LOCK:
        rows = _rows()
        return {"scorecard": rules.scorecard(rows, data.ADS, pay_on),
                "capacity": rules.capacity(rows, data.ADS, new_rollouts)}


@app.post("/api/reset")
def reset():
    with LOCK:
        STATE.clear()
        STATE.update(fresh())
        return {"status": "reset"}
