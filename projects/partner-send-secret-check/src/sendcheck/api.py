"""One page, one action. The server keeps nothing between requests, so visitors cannot see each other."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from . import check, report, script, sit

app = FastAPI(title="May this file go?", docs_url=None, redoc_url=None, openapi_url=None)
PAGE = Path(__file__).parent / "web" / "index.html"


class Ask(BaseModel):
    case: str = Field(max_length=40)
    setting: str = Field(max_length=10)
    previous: str = Field("label", max_length=10)


def attachment(data, name, media):
    return Response(data, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/start")
def start():
    people = check.FIRM["people"]
    cases = [{"id": c["id"], "short": c["short"], "file": report.filename(c), "to": c["to_label"],
              "recipient": c["recipient"], "from": people[c["sender"]]["name"], "role": people[c["sender"]]["role"],
              "site": c["site"]} for c in report.CASES.values()]
    return {"cases": cases, "settings": check.SETTINGS}


@app.post("/api/check")
def run(ask: Ask):
    if ask.case not in report.CASES or ask.setting not in check.SETTINGS or ask.previous not in check.SETTINGS:
        raise HTTPException(422, "Unknown file or setting.")
    return report.answer(ask.case, ask.setting, ask.previous)


@app.get("/files/{case_id}")
def sample(case_id: str):
    if case_id not in report.CASES:
        raise HTTPException(404, "No such file.")
    name = report.filename(report.CASES[case_id]).encode("ascii", "ignore").decode()
    return attachment(report.DATA_FILES[case_id], name, "application/octet-stream")


@app.get("/rule-package.xml")
def package():
    # Purview asks for the file in Unicode (UTF-16).
    text = sit.PACKAGE.read_text(encoding="utf-8").replace('encoding="UTF-8"', 'encoding="UTF-16"')
    return attachment(text.encode("utf-16"), "process-secrets.xml", "application/xml")


@app.get("/policy.ps1")
def policy():
    return attachment(script.POLICY.encode("utf-8-sig"), "process-secrets-policy.ps1", "text/plain; charset=utf-8")
