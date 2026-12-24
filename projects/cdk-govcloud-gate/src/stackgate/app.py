import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .rules import FIXES, review
from .stack import template

app = FastAPI(title="CDK GovCloud gate")
Fix = Annotated[list[str] | None, Query()]
STATIC = Path(__file__).parent / "static"


def _known(fix: list[str] | None) -> list[str]:
    fix = fix or []
    unknown = sorted(set(fix) - set(FIXES))
    if unknown:
        raise HTTPException(422, f"unknown fix: {', '.join(unknown)}")
    return fix


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/review")
def get_review(fix: Fix = None):
    return review(template(_known(fix))) | {"applied": sorted(set(fix or [])), "all": list(FIXES)}


@app.get("/api/template")
def get_template(fix: Fix = None):
    return template(_known(fix))


@app.get("/api/evidence.csv")
def evidence(fix: Fix = None):
    stack = template(_known(fix))
    result = review(stack)
    digest = hashlib.sha256(json.dumps(stack, sort_keys=True).encode()).hexdigest()
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["control", "title", "status", "open findings", "resources", "template sha256"])
    for c in result["controls"]:
        open_ = [f for f in result["findings"] if c["id"] in f["controls"]]
        writer.writerow([c["id"], c["title"], "met" if c["met"] else "not met",
                         "; ".join(f["title"] for f in open_),
                         "; ".join(r for f in open_ for r in f["resources"]), digest])
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=evidence.csv"})


class Upload(BaseModel):
    template: str = Field(max_length=300_000)


@app.post("/api/check")
def check(body: Upload):
    try:
        parsed = json.loads(body.template)
        resources = parsed["Resources"]
        if not resources or not all(isinstance(r, dict) for r in resources.values()):
            raise ValueError
        return review(parsed)
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise HTTPException(422, "Paste a CloudFormation template as JSON with a Resources object.") from None
