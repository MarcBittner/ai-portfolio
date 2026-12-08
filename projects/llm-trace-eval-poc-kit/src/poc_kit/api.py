"""FastAPI service: trace evals, judge calibration, failure clusters, regression gate, POC sheet."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from . import __version__, llm
from . import evaluate as ev
from .data import SLICES, SYSTEMS, build_dataset
from .store import Store

STATIC = Path(__file__).parent / "static"
MAX_UPLOAD = 300


class CaseIn(BaseModel):
    trace_id: str
    mode: str


class UploadIn(BaseModel):
    traces: list[dict]


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


def _clean_upload(raw: list[dict]) -> list[dict]:
    if not raw or len(raw) > MAX_UPLOAD:
        raise HTTPException(422, f"send between 1 and {MAX_UPLOAD} traces")
    out = []
    for i, t in enumerate(raw):
        try:
            spans = [{"kind": str(s["kind"]), "name": str(s.get("name", "")), "args": dict(s.get("args", {})),
                      "result": dict(s.get("result", {})), "ms": float(s["ms"])} for s in t["spans"]]
            out.append({
                "trace_id": str(t.get("trace_id", f"upload:{i}"))[:80], "system": "uploaded",
                "slice": str(t.get("slice", "uploaded"))[:40], "question": str(t["question"])[:500],
                "answer": str(t["answer"])[:1000], "spans": spans,
                "total_ms": float(t.get("total_ms", sum(s["ms"] for s in spans))),
                "tokens_in": int(t.get("tokens_in", 0)), "tokens_out": int(t.get("tokens_out", 0)),
                "cost_usd": float(t.get("cost_usd", 0.0)),
                "expected_tools": t.get("expected_tools"), "expected_order_id": t.get("expected_order_id"),
                "human": t.get("human"),
            })
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(422, f"trace {i}: missing or malformed field {e}") from e
    return out


def create_app(db_path: str | None = None) -> FastAPI:
    if db_path is None:
        db_path = os.path.join(os.environ.get("DATA_DIR", "/tmp"), "poc_kit.db")
    store = Store(db_path)
    traces = build_dataset()
    by_id = {t["trace_id"]: t for t in traces}
    by_sys = {s: [t for t in traces if t["system"] == s] for s in SYSTEMS}
    runs = {s: ev.run_eval(by_sys[s]) for s in SYSTEMS}
    all_cal = ev.run_eval(traces)["calibration"]
    app = FastAPI(title="llm-trace-eval-poc-kit", version=__version__)

    def system(name: str) -> str:
        if name not in SYSTEMS:
            raise HTTPException(404, f"unknown system {name}")
        return name

    def pub(run: dict) -> dict:
        return {k: v for k, v in run.items() if k != "evals"}

    @app.get("/health")
    def health():
        return {"status": "ok", "version": __version__, "traces": len(traces)}

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/dataset")
    def dataset():
        return {"systems": SYSTEMS, "slices": SLICES, "traces": len(traces), "per_system": len(by_sys["v1"]),
                "baseline": "v1", "latency_budget_ms": 4500, "judge_calibration": all_cal,
                "regression_cases": len(store.all())}

    @app.get("/api/eval")
    def eval_one(system_name: str = "v1"):
        return {"system": system(system_name), **pub(runs[system_name])}

    @app.get("/api/compare")
    def compare(candidate: str = "v2", baseline: str = "v1"):
        b, c = runs[system(baseline)], runs[system(candidate)]
        return {"baseline": {"system": baseline, **pub(b)}, "candidate": {"system": candidate, **pub(c)},
                "gate": ev.gate(b, c, all_cal), "calibration": all_cal}

    @app.get("/api/traces")
    def list_traces(system_name: str = "v1", slice: str | None = None, failed: bool = False):
        run = runs[system(system_name)]
        rows = []
        for t, e in zip(by_sys[system_name], run["evals"], strict=True):
            if slice and t["slice"] != slice:
                continue
            if failed and e["passed"] and "judge_missed" not in e["modes"]:
                continue
            rows.append({"trace_id": t["trace_id"], "slice": t["slice"], "question": t["question"],
                         "passed": e["passed"], "modes": e["modes"], "total_ms": t["total_ms"],
                         "false_alarm": e["judge"]["flag"] and not t["human"]["hallucinated"] and e["tools"]["ok"] is not False})
        rows.sort(key=lambda r: r["false_alarm"])
        return {"count": len(rows), "traces": rows}

    @app.get("/api/traces/{trace_id:path}")
    def one_trace(trace_id: str):
        t = by_id.get(trace_id)
        if not t:
            raise HTTPException(404, "unknown trace")
        e = runs[t["system"]]["evals"][by_sys[t["system"]].index(t)]
        return {"trace": t, "eval": e}

    @app.post("/api/judge-llm/{trace_id:path}")
    def judge_llm(trace_id: str, req: Request):
        t = by_id.get(trace_id)
        if not t:
            raise HTTPException(404, "unknown trace")
        return llm.llm_judge(t, _visitor(req))

    @app.get("/api/clusters")
    def cluster_view(system_name: str = "v3"):
        run = runs[system(system_name)]
        return {"system": system_name, "clusters": ev.clusters(by_sys[system_name], run["evals"])}

    @app.post("/api/regression-cases")
    def add_case(body: CaseIn):
        t = by_id.get(body.trace_id)
        if not t:
            raise HTTPException(404, "unknown trace")
        expected = "tools: " + ", ".join(t["expected_tools"]) + (
            "; every figure must come from a tool result" if body.mode.startswith(("ungrounded", "judge")) else "")
        created = store.add(t, body.mode, expected)
        return {"created": created, "regression_cases": store.all()}

    @app.get("/api/regression-cases")
    def list_cases():
        return {"regression_cases": store.all()}

    def sheet(candidate: str, req: Request | None = None, narrate: bool = True):
        b, c = runs["v1"], runs[system(candidate)]
        g = ev.gate(b, c, all_cal)
        rows = ev.criteria(b, c, all_cal, g)
        decision = "proceed" if all(r["met"] for r in rows) else "do not promote yet"
        visitor = _visitor(req) if req else ""
        story = llm.narrate(candidate, rows, g["decision"], visitor) if narrate else llm.template(candidate, rows, g["decision"])
        return rows, g, decision, story

    @app.get("/api/poc-sheet")
    def poc_sheet(candidate: str = "v2"):
        rows, g, decision, story = sheet(candidate, narrate=False)
        return {"candidate": candidate, "criteria": rows, "gate": g, "decision": decision, "narrative": story}

    @app.get("/api/poc-narrative")
    def poc_narrative(req: Request, candidate: str = "v2"):
        return sheet(candidate, req)[3]

    @app.get("/api/poc-sheet.md", response_class=PlainTextResponse)
    def poc_sheet_md(req: Request, candidate: str = "v2"):
        rows, g, decision, story = sheet(candidate, req)
        return ev.sheet_markdown(candidate, rows, g["decision"], f"{story['text']} ({story['label'] or story['source']})")

    @app.get("/api/sample-traces")
    def sample(n: int = 4):
        return {"traces": [{k: v for k, v in t.items() if k not in ("system", "case_id")}
                           for t in by_sys["v2"][: max(1, min(n, 10))]]}

    @app.post("/api/upload")
    def upload(body: UploadIn):
        ts = _clean_upload(body.traces)
        run = ev.run_eval(ts)
        failing = [{"trace_id": t["trace_id"], "slice": t["slice"], "modes": e["modes"],
                    "rationale": e["judge"]["rationale"]} for t, e in zip(ts, run["evals"], strict=True) if not e["passed"]]
        return {"summary": pub(run), "failing": failing, "clusters": [
            {k: v for k, v in c.items() if k != "examples"} for c in ev.clusters(ts, run["evals"])]}

    return app


app = create_app()
