from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from radoncall import alerts, gateway, review
from radoncall.diagnose import approve, diagnose
from radoncall.evaluate import evaluate
from radoncall.incidents import BY_ID, INCIDENTS, SLO_SECONDS, SLO_TARGET

app = FastAPI(title="Radiology report on-call desk")
PAGE = Path(__file__).parent / "static" / "index.html"


class Approval(BaseModel):
    approver: str = Field("", max_length=60)


class Draft(BaseModel):
    text: str = Field(max_length=4000)


def _incident(iid: str):
    inc = BY_ID.get(iid)
    if not inc:
        raise HTTPException(404, "unknown incident")
    return inc


@app.get("/")
def index():
    return FileResponse(PAGE)


@app.get("/health")
def health():
    return {"status": "ok", "gateway": gateway.configured()}


@app.get("/api/incidents")
def incidents():
    return {"slo": {"seconds": SLO_SECONDS, "target": SLO_TARGET},
            "incidents": [{"id": i.id, "title": i.title, "page": i.page, "team": i.team,
                           "delayed_studies": i.delayed_studies, "minutes": i.minutes} for i in INCIDENTS]}


@app.get("/api/incidents/{iid}")
def incident(iid: str):
    return diagnose(_incident(iid))


@app.post("/api/incidents/{iid}/approve")
def approval(iid: str, body: Approval):
    return approve(_incident(iid), body.approver)


@app.get("/api/incidents/{iid}/review")
def review_template(iid: str):
    inc = _incident(iid)
    return {**review.verdict(inc, review.template(inc)), "source": "built-in template",
            "blaming_example": review.blaming_example(inc)}


@app.post("/api/incidents/{iid}/review/model")
def review_model(iid: str, request: Request):
    visitor = request.headers.get("x-forwarded-for", "local").split(",")[0].strip()
    return review.model_draft(_incident(iid), visitor)


@app.post("/api/incidents/{iid}/review/check")
def review_check(iid: str, body: Draft):
    return review.verdict(_incident(iid), body.text)


@app.get("/api/hl7")
def hl7():
    return {"raw": review.HL7_SAMPLE.replace("\r", "\n"), "redacted": review.redact(review.HL7_SAMPLE).replace("\r", "\n")}


@app.get("/api/alerts")
def alert_replay():
    return alerts.compare()


@app.get("/api/eval")
def eval_report():
    return evaluate()
