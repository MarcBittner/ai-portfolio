from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, rules

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Utility expansion case desk")


class Case(BaseModel):
    account: Literal["north", "lake", "mesa", "river"]
    module: Literal["ev", "peak", "bill", "ee"]
    adoption_pct: float | None = Field(None, ge=0, le=100)
    price: float | None = Field(None, ge=0, le=10)
    value_per_kw: float = Field(data.VALUE_PER_KW, ge=0, le=500)

    def compute(self) -> dict:
        if self.module in data.ACCOUNTS[self.account]["owned"]:
            raise HTTPException(409, "module: this utility already has it")
        return rules.case(self.account, self.module, self.adoption_pct, self.price, self.value_per_kw)


class Draft(Case):
    text: str = Field(max_length=4000)


class Rfp(BaseModel):
    manual: dict[str, str] = Field(default_factory=dict, max_length=10)
    reviewed: list[str] = Field(default_factory=list, max_length=10)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/accounts")
def accounts() -> list[dict]:
    return [
        {"id": k, "name": a["name"], "meters": a["meters"], "goal": a["goal"],
         "owned": [data.MODULES[m]["name"] for m in a["owned"]], "options": rules.ranked(k)}
        for k, a in data.ACCOUNTS.items()
    ]


@app.post("/api/case")
def build_case(body: Case) -> dict:
    c = body.compute()
    return c | {"draft": rules.draft(c), "sample_ai_text": rules.sample_ai_text(c)}


@app.post("/api/check")
def check(body: Draft) -> dict:
    return rules.check(body.compute(), body.text)


@app.post("/api/rfp")
def rfp(body: Rfp) -> dict:
    if any(len(v) > 600 for v in body.manual.values()):
        raise HTTPException(422, "manual: each answer is at most 600 characters")
    return rules.rfp(body.manual, body.reviewed)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
