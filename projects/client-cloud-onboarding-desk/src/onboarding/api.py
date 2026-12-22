import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse

from onboarding import ai, plan, rules

HERE = Path(__file__).parent
app = FastAPI(title="client-cloud-onboarding-desk")


def checked(discovery) -> dict:
    try:
        if len(json.dumps(discovery)) > 200_000:
            raise ValueError("discovery file is over 200 KB")
        return rules.validate(discovery)
    except (TypeError, ValueError) as e:
        raise HTTPException(422, str(e)) from None


def report(d: dict) -> dict:
    findings = rules.assess(d)
    return {"discovery": d, "findings": findings, "waves": plan.waves(findings),
            "servers": plan.recommendations(d), "blockers": sum(f["blocker"] for f in findings)}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(HERE / "web" / "index.html")


@app.get("/api/sample")
def sample():
    return json.loads((HERE / "sample.json").read_text())


@app.post("/api/assess")
def assess(discovery: dict):
    return report(checked(discovery))


@app.post("/api/fix")
def fix(body: dict):
    d = checked(body.get("discovery"))
    fid = body.get("id")
    if fid not in {f["id"] for f in rules.assess(d)}:
        raise HTTPException(404, "that finding is not open")
    return report(rules.fix(d, fid))


@app.post("/api/powershell", response_class=PlainTextResponse)
def powershell(discovery: dict):
    return plan.powershell(rules.assess(checked(discovery)))


@app.post("/api/terraform", response_class=PlainTextResponse)
def terraform(discovery: dict):
    return plan.terraform(checked(discovery))


@app.post("/api/record", response_class=PlainTextResponse)
def record(discovery: dict):
    d = checked(discovery)
    return plan.record(d, rules.assess(d))


@app.post("/api/note")
def note(discovery: dict, request: Request):
    return ai.note(rules.assess(checked(discovery)), request.client.host if request.client else "")
