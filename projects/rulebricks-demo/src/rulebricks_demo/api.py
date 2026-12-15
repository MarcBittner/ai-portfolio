from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from rulebricks_demo import __version__, ask, engine
from rulebricks_demo.engine import PROMOS, REGIONS, TIERS, Row
from rulebricks_demo.seed import COMPANY, Session, Store

DIST = Path(os.environ.get("WEB_DIST", Path(__file__).resolve().parents[2] / "web" / "dist"))
store = Store()
app = FastAPI(title="rulebricks-demo", version=__version__)

SID = Header(default="shared", alias="x-session")


class OrderInput(BaseModel):
    tier: str
    total: float = Field(ge=0, le=1_000_000)
    region: str
    promo: str = "none"

    def env(self) -> dict[str, Any]:
        if self.tier not in TIERS or self.region not in REGIONS or self.promo not in PROMOS:
            raise HTTPException(
                422,
                f"tier is one of {list(TIERS)}, region one of {list(REGIONS)}, promo one of {list(PROMOS)}",
            )
        return self.model_dump()


class RowPatch(BaseModel):
    name: str | None = None
    tier: list[str] | None = None
    region: list[str] | None = None
    promo: list[str] | None = None
    total_min: float | None = None
    total_max: float | None = None
    clear_total_max: bool = False
    discount: int | None = None
    approval: bool | None = None


class EvalRequest(BaseModel):
    version: int | None = None
    input: OrderInput


class BacktestRequest(BaseModel):
    base: int | None = None
    candidate: int | None = None


class AskRequest(BaseModel):
    text: str = Field(max_length=300)
    use_model: bool = False


class AcceptRequest(BaseModel):
    proposal: ask.Proposal


def _row_out(n: int, r: Row) -> dict[str, Any]:
    return {**r.model_dump(), "n": n, "expr": engine.row_expr(r)}


def _ver_meta(s: Session) -> list[dict[str, Any]]:
    return [
        {"n": v.n, "status": v.status, "note": v.note, "author": v.author, "date": v.date,
         "rows": len(v.rows)}
        for v in s.versions
    ]


def _need_version(s: Session, n: int | None, default: Any) -> Any:
    v = default if n is None else s.version(n)
    if v is None:
        raise HTTPException(404, f"version {n} not found")
    return v


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "version": __version__}


@app.get("/api/state")
def state(sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    d = s.draft
    return {
        "company": COMPANY,
        "domains": {"tier": TIERS, "region": REGIONS, "promo": PROMOS},
        "versions": _ver_meta(s),
        "draft": d.n,
        "live": s.live.n,
        "rows": [_row_out(n, r) for n, r in enumerate(d.rows, 1)],
        "check": engine.analyze(d.rows),
        "cases": s.run_cases(d.rows),
        "orders": len(engine.ORDERS),
        "diff": engine.diff(s.live.rows, d.rows),
        "sample": {"tier": "gold", "total": 750, "region": "east", "promo": "none"},
    }


@app.post("/api/reset")
def reset(sid: str = SID) -> dict[str, str]:
    store.reset(sid)
    return {"status": "reset"}


@app.put("/api/draft/rows/{row_id}")
def edit_row(row_id: str, patch: RowPatch, sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    d = s.draft
    idx = next((i for i, r in enumerate(d.rows) if r.id == row_id), None)
    if idx is None:
        raise HTTPException(404, "row not found")
    data = d.rows[idx].model_dump()
    changes = patch.model_dump(exclude_none=True, exclude={"clear_total_max"})
    data.update(changes)
    if patch.clear_total_max:
        data["total_max"] = None
    try:
        d.rows[idx] = Row(**data)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"row": _row_out(idx + 1, d.rows[idx]), "check": engine.analyze(d.rows)}


@app.post("/api/evaluate")
def evaluate(req: EvalRequest, sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    v = _need_version(s, req.version, s.draft)
    outcome, trace, ms = engine.timed_evaluate(v.rows, req.input.env())
    return {"version": v.n, "outcome": outcome.model_dump(), "trace": trace,
            "eval_ms": round(ms, 3)}


@app.post("/api/backtest")
def backtest(req: BacktestRequest, sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    base = _need_version(s, req.base, s.live)
    cand = _need_version(s, req.candidate, s.draft)
    res = engine.backtest(base.rows, cand.rows)
    return {
        "base": base.n,
        "candidate": cand.n,
        **res,
        "diff": engine.diff(base.rows, cand.rows),
    }


@app.get("/api/diff")
def diff(a: int, b: int, sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    return engine.diff(_need_version(s, a, None).rows, _need_version(s, b, None).rows)


@app.post("/api/cases/{case_id}/accept-current")
def accept_current(case_id: str, sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    case = next((c for c in s.cases if c.id == case_id), None)
    if case is None:
        raise HTTPException(404, "case not found")
    outcome, _ = engine.evaluate(s.draft.rows, case.input)
    case.expect_discount = outcome.discount_pct
    case.expect_approval = outcome.approval_required
    return {"cases": s.run_cases(s.draft.rows)}


@app.post("/api/publish")
def publish(sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    d = s.draft
    results = s.run_cases(d.rows)
    failing = [r for r in results if not r["ok"]]
    check = engine.analyze(d.rows)
    if failing or not check["clean"]:
        parts = [
            f"case \"{f['name']}\" expected {f['expected']['discount_pct']}% but row "
            f"{f['row_n']} ({f['row_name']}) gave {f['got']['discount_pct']}%"
            if f["row_n"]
            else f"case \"{f['name']}\" matched no row"
            for f in failing
        ]
        if not check["clean"]:
            parts.append("the table has an overlap or a gap")
        raise HTTPException(
            409,
            {"blocked": True, "message": "Publish blocked: " + "; ".join(parts),
             "failing": failing, "check": check},
        )
    d.status = "published"
    nxt = d.model_copy(deep=True)
    nxt.n = d.n + 1
    nxt.status = "draft"
    nxt.note = "Next draft"
    s.versions.append(nxt)
    return {"published": d.n, "endpoint": f"/decisions/discounts/v{d.n}", "next_draft": nxt.n,
            "cases_passed": len(results)}


@app.post("/api/ask")
def ask_endpoint(req: AskRequest, sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    parser = ask.MODEL_LABEL if req.use_model else ask.RULES_LABEL
    try:
        proposal = ask.parse_model(req.text) if req.use_model else ask.parse_rules(req.text)
    except ask.AskError as exc:
        return {"parser": parser, "error": str(exc)}
    verdict = ask.validate(s.draft.rows, proposal, s.next_row)
    verdict.pop("_rows", None)
    return {"parser": parser, "proposal": proposal.model_dump(), "verdict": verdict,
            "expr_preview": _preview(proposal)}


def _preview(p: ask.Proposal) -> str:
    return engine.row_expr(
        Row(id="p", name="p", tier=p.tier, region=p.region, promo=p.promo, total_min=p.total_min,
            total_max=p.total_max, discount=p.discount, approval=bool(p.approval))
    )


@app.post("/api/ask/accept")
def ask_accept(req: AcceptRequest, sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    verdict = ask.validate(s.draft.rows, req.proposal, s.next_row)
    if not verdict["ok"]:
        raise HTTPException(409, {"blocked": True, "message": verdict["message"], "verdict": verdict})
    s.draft.rows = verdict["_rows"]
    s.next_row += verdict["ids_used"]
    return {"accepted": verdict["kind"], "rows": len(s.draft.rows),
            "check": engine.analyze(s.draft.rows)}


@app.post("/decisions/discounts/v{n}")
def decide(n: int, body: OrderInput, sid: str = SID) -> dict[str, Any]:
    s = store.get(sid)
    v = s.version(n)
    if v is None:
        raise HTTPException(404, f"discounts v{n} does not exist")
    if v.status != "published":
        raise HTTPException(409, f"discounts v{n} is a draft; publish it first")
    outcome, _, ms = engine.timed_evaluate(v.rows, body.env())
    return {"version": n, **outcome.model_dump(), "eval_ms": round(ms, 3)}


_PLACEHOLDER = (
    "<!doctype html><title>rulebricks-demo</title>"
    "<p>The web front end is not built. Run <code>npm ci &amp;&amp; npm run build</code> in web/.</p>"
)

if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def index() -> Any:
    page = DIST / "index.html"
    return FileResponse(page) if page.is_file() else HTMLResponse(_PLACEHOLDER)
