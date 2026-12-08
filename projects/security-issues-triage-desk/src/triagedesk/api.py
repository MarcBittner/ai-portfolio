import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from triagedesk import __version__, gateway, rubric
from triagedesk.data import ISSUES, SAMPLES, TODAY

STATIC = Path(__file__).parent / "static"
BY_ID = {i["id"]: i for i in ISSUES}
COUNTERS = {"model_calls": 0, "drafts_rejected": 0}
_lock = threading.Lock()
app = FastAPI(title="security-issues-triage-desk", version=__version__)


class Finding(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    text: str = Field(default="", max_length=400)
    exposure: str = Field(pattern="^(internet|internal|isolated)$")
    exploit: str = Field(pattern="^(public|known|theoretical)$")
    data: str = Field(pattern="^(regulated|confidential|internal)$")
    audit: bool
    compensating: str = Field(pattern="^(none|partial|strong)$")
    blast: str = Field(pattern="^(multi|single)$")
    cloud: bool = False
    reporter_priority: str = Field(default="Medium", pattern="^(Critical|High|Medium|Low)$")
    use_model: bool = False


class ModelAsk(BaseModel):
    use_model: bool = False


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else ""))[:64]


def draft(system: str, prompt: str, template: str, allowed_nums: set[str], allowed_ids: set[str], visitor: str,
          max_tokens: int = 110) -> dict:
    """Model text only if it passes the figure and ticket-id checks; otherwise the template, with the reason."""
    out = {"text": template, "drafted_by": "template", "model": None, "check": None}
    try:
        g = gateway.chat(system, prompt, visitor, max_tokens)
    except RuntimeError as e:
        out["note"] = f"Model not used: {e}. Template text shown."
        return out
    with _lock:
        COUNTERS["model_calls"] += 1
    out["model"] = {"tier": g["tier"], "label": g["label"], "model": g["model"], "ms": g["ms"]}
    if g["tier"] == "offline":
        out["note"] = "The gateway answered from its offline tier (no language model). Template text shown."
        return out
    ok1, why1 = rubric.numbers_ok(g["text"], allowed_nums)
    ok2, why2 = rubric.ids_ok(g["text"], allowed_ids)
    out["check"] = why1 if not ok1 else why2
    if ok1 and ok2 and g["text"].strip():
        out["text"], out["drafted_by"] = g["text"].strip(), f"model ({g['tier']} tier)"
    else:
        with _lock:
            COUNTERS["drafts_rejected"] += 1
        out["note"] = f"Model draft rejected: {out['check']}. Template text shown."
        out["rejected_draft"] = g["text"].strip()
    return out


def _public(i: dict) -> dict:
    t = rubric.triage(i)
    return {k: i.get(k) for k in ("id", "title", "status", "reporter", "assignee", "due", "created", "accepted", "cloud")} | {
        "tier": t["tier"], "score": t["score"], "reporter_priority": i["reporter_priority"]}


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "issues": len(ISSUES)}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/board")
def board() -> dict:
    return {"today": TODAY.isoformat(), "gateway": bool(gateway.URL), "metrics": rubric.metrics(ISSUES),
            "issues": [_public(i) for i in ISSUES], "samples": SAMPLES, "counters": COUNTERS}


@app.get("/api/issue/{iid}")
def issue(iid: str) -> dict:
    if iid not in BY_ID:
        raise HTTPException(404, "unknown ticket")
    i = BY_ID[iid]
    return {**i, "triage": rubric.triage(i), "gate": rubric.analysis_gate(i)}


@app.post("/api/triage")
def triage(body: Finding, request: Request) -> dict:
    f = body.model_dump()
    t = rubric.triage(f)
    d = t["dimensions"]
    template = (f"{t['tier']} ({t['score']}/100). Exploitability {d['exploitability']}/3, blast radius {d['blast_radius']}/3, "
                f"data sensitivity {d['data_sensitivity']}/3, audit linkage {d['audit_linkage']}/3, control gap {d['control_gap']}/3. "
                f"Reporter said {t['reporter_priority']}: {t['action']} the priority. Due {t['due']} ({t['sla_days']} days).")
    if body.use_model:
        system = ("You are a security TPM. Write two plain sentences defending this priority to the system owner. "
                  "Use only the facts and numbers given. Do not add ticket ids.")
        prompt = (f"Finding: {body.title}. {body.text}\nExposure {f['exposure']}, exploit {f['exploit']}, data {f['data']}, "
                  f"audit-linked {f['audit']}, compensating controls {f['compensating']}, blast {f['blast']}.\n"
                  f"Rubric result: {t['tier']}, score {t['score']}, reporter said {t['reporter_priority']}, due {t['due']}.")
        t["rationale"] = draft(system, prompt, template, rubric.allowed_numbers(t, f), set(), _visitor(request))
    else:
        t["rationale"] = {"text": template, "drafted_by": "template", "model": None}
    return t


@app.post("/api/gate/{iid}")
def gate(iid: str, body: ModelAsk, request: Request) -> dict:
    if iid not in BY_ID:
        raise HTTPException(404, "unknown ticket")
    i = BY_ID[iid]
    g = rubric.analysis_gate(i)
    if g["ready"]:
        g["message"] = {"text": "Handoff-ready: root cause, remediation, impacted systems and acceptance criteria are all documented.",
                        "drafted_by": "template", "model": None}
        return g
    labels = {"root_cause": "root cause", "remediation": "a specific remediation", "impacted": "named impacted systems and teams",
              "acceptance": "verifiable acceptance criteria"}
    need = ", ".join(labels[m] for m in g["missing"])
    template = f"{iid} is not ready for handoff. Please add: {need}. It returns to triage until they are documented."
    if body.use_model:
        system = "You are a security TPM. Write a short, polite note to the reporter listing exactly what the ticket still needs. Do not invent facts."
        prompt = f"Ticket {iid}: {i['title']}. Missing before handoff: {need}. Write 2 sentences."
        g["message"] = draft(system, prompt, template, rubric.allowed_numbers(iid), {iid}, _visitor(request), 80)
    else:
        g["message"] = {"text": template, "drafted_by": "template", "model": None}
    return g


@app.get("/api/escalations")
def escalations() -> list[dict]:
    return rubric.escalations(ISSUES)


@app.get("/api/hygiene")
def hygiene() -> dict:
    return rubric.hygiene(ISSUES)


@app.get("/api/guardrails")
def guardrails() -> list[dict]:
    return rubric.guardrail_candidates(ISSUES)


def _rollup_template(m: dict, esc: list[dict]) -> str:
    o = m["open_by_tier"]
    return (f"{m['open']} security issues are open ({o['Critical']} Critical, {o['High']} High, {o['Medium']} Medium, {o['Low']} Low); "
            f"{m['closed']} closed. {m['overdue']} are overdue, {m['not_accepted']} are not yet accepted by an owner, and "
            f"{m['slipped_due_dates']} have moved their due date. {len(esc)} escalations are active.")


@app.post("/api/rollup")
def rollup(body: ModelAsk, request: Request) -> dict:
    m = rubric.metrics(ISSUES)
    esc = rubric.escalations(ISSUES)
    template = _rollup_template(m, esc)
    out = {"metrics": m, "escalations": len(esc)}
    if body.use_model:
        system = ("You write the monthly security issues rollup for leadership in three plain sentences. "
                  "Use only the figures given; never add a figure.")
        prompt = f"Figures: {template}"
        out["narrative"] = draft(system, prompt, template, rubric.allowed_numbers(m, len(esc)), set(), _visitor(request), 130)
    else:
        out["narrative"] = {"text": template, "drafted_by": "template", "model": None}
    return out
