from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import autofix, data, llm, metrics, narrate, policy, secretscan
from .evaluate import run as run_eval
from .exceptions import Registry

app = FastAPI(title="secure-delivery-policy-desk", version="0.1.0")
STATIC = Path(__file__).parent / "static"
registry = Registry()
modes = dict(data.MODES)


def _visitor(req: Request) -> str:
    fwd = req.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (req.client.host if req.client else "")


class PromoteReq(BaseModel):
    check: str
    to: str
    apply: bool = False
    suppress_repeated: bool = False


class PushReq(BaseModel):
    diff: str = Field(max_length=12000)
    use_llm: bool = False


class ExceptionReq(BaseModel):
    finding: str | None = None
    rule: str | None = None
    repo: str | None = None
    severity: str | None = None
    check: str | None = None
    owner: str = ""
    reason: str = ""
    expiry: str = ""


class PrReq(BaseModel):
    rule: str
    use_llm: bool = False


class FixReq(BaseModel):
    repo: str
    advisory: str
    use_llm: bool = False


@app.get("/health")
def health() -> dict[str, Any]:
    return {"ok": True, "llm_gateway": llm.enabled()}


@app.get("/api/estate")
def estate() -> dict[str, Any]:
    return {"today": data.TODAY.isoformat(), "checks": data.CHECKS, "modes": modes, "check_minutes": data.CHECK_MINUTES,
            "repos": [{"name": r, **v, "coverage": {c: {"state": s, "note": n} for c, (s, n) in data.COVERAGE[r].items()}} for r, v in data.REPOS.items()],
            "summary": metrics.coverage(), "ai_assets": data.AI_ASSETS}


@app.get("/api/findings")
def findings() -> list[dict[str, Any]]:
    active = {e["finding"] for e in registry.active() if e["finding"]}
    out = []
    for f in data.FINDINGS:
        d = policy.decide(f, modes)
        out.append({**f, "decision": d, "excepted": f["id"] in active})
    return out


@app.post("/api/promote")
def promote(req: PromoteReq) -> dict[str, Any]:
    if req.check not in data.CHECKS or req.to not in policy.MODE_ORDER:
        raise HTTPException(400, "unknown check or mode")
    res = policy.promote(req.check, req.to, modes, frozenset(r["rule"] for r in registry.repeated()) if req.suppress_repeated else frozenset())
    if req.apply and res["verdict"] in ("promote", "ok to relax"):
        modes[req.check] = req.to
    res["applied"] = req.apply and res["verdict"] in ("promote", "ok to relax")
    return res


@app.post("/api/modes/reset")
def reset_modes() -> dict[str, Any]:
    modes.update(data.MODES)
    return {"modes": modes}


@app.get("/api/push/sample")
def push_sample() -> dict[str, str]:
    return {"diff": secretscan.SAMPLE_DIFF}


@app.post("/api/push")
def push(req: PushReq, request: Request) -> dict[str, Any]:
    found = secretscan.scan_diff(req.diff)
    v = secretscan.verdict(found)
    msg = None
    if found:
        files = sorted({f["file"] for f in found})
        template = (f"Push blocked: {len(found)} secret(s) in {', '.join(files)}. Remove the value, read it from the environment or the secrets manager, "
                    "and rotate anything that was already pushed. If a hit is a harmless test dummy, request a time-boxed exception.")
        prompt = "A push was blocked by secret scanning. Write the message the engineer sees, saying what to do. Hits: " + "; ".join(
            f"{f['file']}:{f['line']} {f['kind']} ({f['masked']})" for f in found)
        msg = narrate.phrase(prompt, template, lambda t: all(x.split("/")[-1] in t for x in files), _visitor(request)) if req.use_llm and llm.enabled() else {"text": template, "source": "offline rules (model not requested)"}
    naive = secretscan.naive_scan(req.diff)
    return {"findings": found, "verdict": v, "message": msg, "naive_flags": len(naive)}


@app.post("/api/exceptions")
def add_exception(req: ExceptionReq) -> dict[str, Any]:
    return registry.request(req.model_dump())


@app.get("/api/exceptions")
def list_exceptions() -> dict[str, Any]:
    return {"today": data.TODAY.isoformat(), "items": registry.items, "active": len(registry.active()), "expired": registry.expired(),
            "repeated": [{k: v for k, v in r.items() if k != "pr"} for r in registry.repeated()], "audit": registry.audit[-12:], "owners": sorted(data.OWNERS)}


@app.post("/api/exceptions/pr")
def exception_pr(req: PrReq, request: Request) -> dict[str, Any]:
    rep = next((r for r in registry.repeated() if r["rule"] == req.rule), None)
    if rep is None:
        raise HTTPException(404, "no repeated pattern for that rule")
    template = f"Replaces {rep['count']} separate exceptions for {rep['rule']} ({', '.join(rep['repos'])}) with one suppression scoped to test fixtures, reviewed again by {rep['pr']['review_by']}."
    prompt = f"Write a pull request description. Rule {rep['rule']} was excepted {rep['count']} times in repos {', '.join(rep['repos'])}; the change replaces them with one path-scoped suppression that expires for review on {rep['pr']['review_by']}."
    desc = narrate.phrase(prompt, template, lambda t: rep["rule"] in t and str(rep["count"]) in t, _visitor(request)) if req.use_llm and llm.enabled() else {"text": template, "source": "offline rules (model not requested)"}
    return {"pattern": {k: v for k, v in rep.items() if k != "pr"}, "pr": rep["pr"], "description": desc}


@app.post("/api/exceptions/reset")
def reset_exceptions() -> dict[str, Any]:
    global registry
    registry = Registry()
    return {"ok": True}


@app.get("/api/advisories")
def advisories() -> list[dict[str, Any]]:
    return [{"repo": repo, "advisory": a, **{k: autofix.reproduce(repo, a)[k] for k in ("package", "installed", "fixed", "vulnerable")}}
            for repo, pk in data.LOCKFILES.items() for a, adv in data.ADVISORIES.items() if adv["package"] in pk]


@app.post("/api/fix")
def fix(req: FixReq, request: Request) -> dict[str, Any]:
    if req.advisory not in data.ADVISORIES or req.repo not in data.LOCKFILES:
        raise HTTPException(404, "unknown repo or advisory")
    res = autofix.propose(req.repo, req.advisory)
    if res["proposal"]:
        p, r = res["proposal"], res["repro"]
        template = autofix.template_text(p, r)
        prompt = (f"Write the pull request description. Package {r['package']} {p['from']} is affected by {p['advisory']} ({r['summary']}). The change bumps it to {p['to']} "
                  f"({p['bump']}), adds a regression test, keeps the required checks, needs human review and can be rolled back by reverting.")
        res["description"] = narrate.phrase(prompt, template, lambda t: autofix.check_text(t, p), _visitor(request)) if req.use_llm and llm.enabled() else {"text": template, "source": "offline rules (model not requested)"}
    return res


@app.get("/api/metrics")
def get_metrics() -> dict[str, Any]:
    return metrics.delivery_metrics(modes, len(registry.active()))


@app.get("/api/eval")
def eval_() -> dict[str, Any]:
    return run_eval()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
