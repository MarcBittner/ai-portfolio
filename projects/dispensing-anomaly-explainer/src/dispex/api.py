from __future__ import annotations

import threading
import time
from collections import Counter, deque
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import data, evals, explain, llm, rules

STATIC = Path(__file__).with_name("static")


class ExplainIn(BaseModel):
    narrator: str = "model"


class CheckIn(BaseModel):
    text: str = Field(max_length=2000)


class DecideIn(BaseModel):
    decision: str = Field(pattern="^(investigate|dismiss)$")
    reason: str = Field(min_length=3, max_length=300)


def create_app() -> FastAPI:
    app = FastAPI(title="dispensing-anomaly-explainer")
    conn = data.connect()
    cases = {c["clinician"]: c for c in rules.cases(conn)}
    lock = threading.Lock()
    audit: deque[dict] = deque(maxlen=100)
    stats: Counter[str] = Counter()
    latencies: deque[float] = deque(maxlen=200)

    def get(cid: str) -> dict:
        if cid not in cases:
            raise HTTPException(404, "no such case")
        return cases[cid]

    def log(action: str, cid: str, detail: str) -> None:
        with lock:
            audit.appendleft({"at": datetime.now(UTC).strftime("%H:%M:%S UTC"), "action": action,
                              "case": cid, "detail": detail})

    @app.get("/health")
    def health():
        return {"status": "ok", "llm_gateway": llm.configured()}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/cases")
    def list_cases():
        return {"cases": list(cases.values()), "model_available": llm.configured()}

    @app.get("/api/cases/{cid}")
    def one(cid: str):
        c = get(cid)
        text = explain.template(c)
        return {"case": c, "explanation": text, "result": explain.check(text, c) if c["rules"] else None,
                "thresholds": {k: rules.THRESHOLDS[k] for k in c["rules"]}}

    @app.post("/api/cases/{cid}/explain")
    def narrate(cid: str, body: ExplainIn, x_visitor_id: str = Header(default="")):
        c = get(cid)
        if not c["rules"]:
            raise HTTPException(409, "no rule fired, so there is nothing to explain")
        fallback = explain.template(c)
        if body.narrator != "model":
            return {"source": "template", "shown": fallback, "note": "Built by code, no model used.",
                    "result": explain.check(fallback, c)}
        started = time.monotonic()
        try:
            reply = llm.chat(explain.SYSTEM, "Draft: " + fallback, visitor=x_visitor_id[:64], max_tokens=200)
        except llm.GatewayError as e:
            stats["model unavailable"] += 1
            log("model unavailable", cid, str(e)[:120])
            return {"source": "template", "shown": fallback, "result": explain.check(fallback, c),
                    "note": f"Model unavailable ({e}). Showing the explanation built by code."}
        latencies.append(time.monotonic() - started)
        text = explain.tidy(reply["text"])
        result = explain.check(text, c)
        who = f"{reply['tier']} tier {reply['label']}".strip()
        if result["passed"]:
            stats["model text shown"] += 1
            log("model text shown", cid, who)
            return {"source": "model", "shown": text, "result": result, "note": f"Written by {who}."}
        failed = [x["name"] for x in result["checks"] if not x["ok"]]
        for name in failed:
            stats[f"rejected: {name}"] += 1
        log("model text rejected", cid, ", ".join(failed))
        return {"source": "template", "shown": fallback, "rejected": text, "result": result,
                "note": f"The {who} reply failed a check, so the explanation built by code is shown."}

    @app.post("/api/cases/{cid}/check")
    def check(cid: str, body: CheckIn):
        c = get(cid)
        if not c["rules"]:
            raise HTTPException(409, "no rule fired, so there is nothing to check")
        return explain.check(body.text, c)

    @app.post("/api/cases/{cid}/decide")
    def decide(cid: str, body: DecideIn):
        if not get(cid)["rules"]:
            raise HTTPException(409, "no rule fired, so there is nothing to decide")
        log(f"reviewer: {body.decision}", cid, body.reason)
        return {"ok": True}

    @app.get("/api/audit")
    def audit_log():
        return list(audit)

    @app.get("/api/eval")
    def evaluation():
        return evals.run()

    @app.get("/api/metrics")
    def metrics():
        calls = sorted(latencies)
        return {"counts": dict(stats), "model_replies": len(calls),
                "median_seconds": round(calls[len(calls) // 2], 1) if calls else None}

    @app.get("/api/rules")
    def rule_text():
        return {"thresholds": rules.THRESHOLDS, "sql": rules.METRICS_SQL.strip()}

    return app


app = create_app()
