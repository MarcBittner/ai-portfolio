"""FastAPI service. Samples run in a rehearsal world; any other code is analysed and never executed."""

from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from automation_gate import __version__, evalrun, llm, rules, samples, sim, validate

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="citizen-automation-safety-gate", version=__version__)
_eval: dict = {}
TRUSTED = {c for s in samples.SAMPLES for c in (s["code"], s["fix"]) if c}


class CodeReq(BaseModel):
    sample_id: str = ""
    code: str = Field(default="", max_length=6000)
    model: bool = False


def resolve(req: CodeReq) -> tuple[str, dict | None]:
    s = samples.BY_ID.get(req.sample_id)
    if req.sample_id and not s:
        raise HTTPException(404, "unknown sample")
    code = req.code or (s["code"] if s else "")
    if not code.strip():
        raise HTTPException(422, "no code to review")
    return code, s


def gate(code: str) -> dict:
    result = rules.check(code)
    result["observed"], result["rehearsal"] = None, "skipped: this code is analysed only, never run"
    if result["verdict"] == "BLOCK":
        result["rehearsal"] = "not run: a blocked script is never executed, even in rehearsal"
    elif code in TRUSTED:
        obs = sim.rehearse(code)
        result["observed"], result["rehearsal"] = obs, "ran against made-up data; nothing was sent"
        result["findings"] += sim.findings_from(obs)
        worst = max(rules.RANK[result["verdict"]],
                    max((2 if f["severity"] == "block" else 1 for f in result["findings"]), default=0))
        result["verdict"] = ["SHIP", "ENGINEER_REVIEW", "BLOCK"][worst]
    return result


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "gateway": bool(llm.GATEWAY)}


@app.get("/api/samples")
def list_samples():
    return [{k: s[k] for k in ("id", "title", "request", "code")} | {"has_fix": bool(s["fix"])}
            for s in samples.SAMPLES]


@app.post("/api/check")
def check(req: CodeReq):
    code, s = resolve(req)
    return {"request": s["request"] if s else "", **gate(code)}


@app.post("/api/explain")
def explain(req: CodeReq, x_visitor_id: str = Header(default="")):
    code, s = resolve(req)
    g = gate(code)
    base = rules_explanation(g)
    if not req.model:
        return {"source": "rules", **base, "note": "written by code from the findings"}
    request = s["request"] if s else "an automation"
    try:
        text, tier, label = llm.chat(
            "You explain an automated code review to a non-engineer. Reply with one JSON object only.",
            llm.explain_prompt(request, g["verdict"], g["findings"], g["observed"]), 200, x_visitor_id)
    except llm.GatewayUnavailable as e:
        return {"source": "rules", **base, "note": f"model unavailable ({e}); showing the rules text"}
    out, problems = validate.explanation(llm.parse_object(text), g["verdict"], g["findings"], g["observed"])
    if out is None:
        return {"source": "rules", **base, "rejected": problems, "tier": tier, "label": label,
                "note": "the model's wording was rejected by the checks; showing the rules text"}
    return {"source": "model", **out, "tier": tier, "label": label,
            "note": "model wording; every number checked against the review and the rehearsal"}


def rules_explanation(g: dict) -> dict:
    if g["verdict"] == "SHIP":
        return {"summary": "No rule objects to this script and the rehearsal found nothing wrong.",
                "next_step": "It can go ahead without an engineer."}
    top = [f["message"] for f in g["findings"] if f["severity"] == "block"] or [
        f["message"] for f in g["findings"]][:2]
    step = ("Do not run it. An engineer must rewrite the flagged part." if g["verdict"] == "BLOCK"
            else "Send it to an engineer with this checklist before it runs for real.")
    return {"summary": " ".join(top[:2]), "next_step": step}


@app.post("/api/fix")
def fix(req: CodeReq, x_visitor_id: str = Header(default="")):
    code, s = resolve(req)
    original = rules.check(code)
    if original["verdict"] == "SHIP":
        raise HTTPException(409, "nothing to fix: the review already passes")
    stored = s["fix"] if s and code == s["code"] else None
    if not req.model:
        if not stored:
            raise HTTPException(409, "no reviewed fix exists for edited code; ask the model")
        return fixed("reviewed fix (stored, written by an engineer)", stored)
    try:
        text, tier, label = llm.chat(
            "You fix Python automation code so it passes a safety review. Reply with code only.",
            llm.fix_prompt(code, original["findings"]), 420, x_visitor_id)
    except llm.GatewayUnavailable as e:
        return fallback(stored, f"model unavailable ({e})")
    new = llm.extract_code(text)
    accepted, problems = validate.fix(original, new)
    if accepted is None:
        return fallback(stored, "the model's fix was rejected", rejected=problems, new=new,
                        tier=tier, label=label)
    return fixed("model-written fix, accepted by the review (analysed only, not run)", new,
                 tier=tier, label=label, source="model")


def fixed(desc: str, code: str, source: str = "reviewed", **extra):
    return {"source": source, "desc": desc, "code": code, "after": gate(code), **extra}


def fallback(stored, why, **extra):
    if stored:
        return {**fixed("reviewed fix (stored, written by an engineer)", stored), "note": why,
                "model_fix_rejected": True, **extra}
    return {"source": "none", "note": why + "; no stored fix exists for edited code", **extra}


@app.get("/api/eval")
def eval_report():
    if not _eval:
        _eval.update(evalrun.report())
    return _eval


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")
