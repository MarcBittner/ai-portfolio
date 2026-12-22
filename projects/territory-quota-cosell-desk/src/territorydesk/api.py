import copy
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import data, rules

app = FastAPI(title="Territory quota and co-sell desk")
accounts = copy.deepcopy(data.ACCOUNTS)
PAGE = Path(__file__).parent / "static" / "index.html"


class PartnerChoice(BaseModel):
    partner: str


def find(account_id):
    for a in accounts:
        if a["id"] == account_id:
            return a
    raise HTTPException(404, "Unknown account")


@app.get("/", include_in_schema=False)
def page():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/territory")
def territory():
    return rules.view(accounts)


@app.post("/api/accounts/{account_id}/slip")
def slip(account_id: str):
    a = find(account_id)
    a["slipped"] = not a["slipped"]
    return rules.view(accounts)


@app.post("/api/accounts/{account_id}/recover")
def recover(account_id: str):
    a = find(account_id)
    if not a["delivery"] or not a["delivery"]["slipping"]:
        raise HTTPException(409, "No late go-live on this account")
    a["delivery"]["recovered"] = True
    return rules.view(accounts)


@app.post("/api/accounts/{account_id}/partner")
def partner(account_id: str, choice: PartnerChoice):
    try:
        rules.assign(accounts, find(account_id), choice.partner)
    except rules.Refused as e:
        raise HTTPException(409, str(e)) from e
    return rules.view(accounts)


@app.post("/api/reset")
def reset():
    accounts[:] = copy.deepcopy(data.ACCOUNTS)
    return rules.view(accounts)
