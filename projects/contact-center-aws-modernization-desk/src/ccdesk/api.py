import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import ai, plan, standards
from .estate import CLIENTS, SERVERS

HERE = Path(__file__).parent
TF = Path(os.environ.get("TERRAFORM_DIR", HERE.parents[1] / "terraform"))

RISKY = '''resource "aws_security_group" "debug" {
  name = "debug-access"
  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_db_instance" "reporting" {
  identifier          = "cc-reporting"
  engine              = "postgres"
  instance_class      = "db.t3.medium"
  allocated_storage   = 100
  username            = "admin_user"
  password            = "changeme123"
  publicly_accessible = true
}

resource "aws_s3_bucket" "exports" {
  bucket = "example-transcript-exports"
}
'''

app = FastAPI(title="Contact center AWS modernization desk")


class PlanRequest(BaseModel):
    client: Literal["retail", "health"] = "retail"
    volume: Literal[1, 2, 3] = 1


class CheckRequest(BaseModel):
    terraform: str = Field(max_length=20000)
    profile: Literal["standard", "regulated"] = "standard"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/estate")
def estate():
    return {"clients": CLIENTS, "servers": SERVERS, "findings": plan.findings(), "today_monthly": plan.today_cost(),
            "risky": RISKY}


@app.get("/api/modules")
def modules():
    return {p.parent.name: p.read_text() for p in sorted(TF.glob("modules/*/main.tf"))}


@app.post("/api/plan")
def make_plan(req: PlanRequest):
    out = plan.build(req.client, req.volume)
    profile = out["client"]["profile"]
    results = [standards.check(t, profile) for t in (out["main_tf"], *modules().values())]
    out["standards"] = {"checked": sum(r["checked"] for r in results),
                        "failed": sum(len(r["findings"]) for r in results)}
    return out


@app.post("/api/check")
def check(req: CheckRequest):
    return standards.check(req.terraform, req.profile)


@app.post("/api/note")
def note(req: PlanRequest, request: Request):
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return ai.review_note(plan.build(req.client, req.volume), visitor)
