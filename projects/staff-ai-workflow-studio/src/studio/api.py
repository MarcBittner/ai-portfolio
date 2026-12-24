from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from studio import __version__, engine, llm
from studio.data import CONCERNS, SAMPLE_NOTES, WORKFLOWS

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="Staff AI workflow studio", version=__version__)

DRAFT_PROMPT = (
    "You draft a short follow-up message from a campus staff member to a student. Warm, plain, under 80 words. "
    "Start with 'Hi [student],' and write to the student as 'you'. Do not repeat the notes back. "
    "Use only facts in the notes. Invent no dates, prices or promises."
)
REPLY_PROMPT = (
    "A colleague hesitates about using AI. Reply in under 90 words as their AI enablement lead. Treat the concern as legitimate, "
    "do not reassure falsely, name what stays with people, and offer a small trial they can stop."
)


def _visitor(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return fwd.split(",")[0].strip() or (request.client.host if request.client else "")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "workflows": len(WORKFLOWS), "gateway": llm.configured()}


@app.get("/api/start")
def start() -> dict:
    return {
        "workflows": [{k: w[k] for k in ("id", "team", "name", "runs", "why")} for w in WORKFLOWS],
        "sample_notes": SAMPLE_NOTES, "concerns": CONCERNS,
    }


class Plan(BaseModel):
    workflow: str = Field(max_length=40)
    approved_for_donor: bool = False


def _plan(p: Plan) -> dict:
    try:
        return engine.redesign(p.workflow, p.approved_for_donor)
    except KeyError as exc:
        raise HTTPException(404, "no such workflow") from exc


@app.post("/api/redesign")
def redesign(p: Plan) -> dict:
    plan = _plan(p)
    return {**plan, "playbook": engine.playbook(plan)}


class Notes(BaseModel):
    notes: str = Field(min_length=1, max_length=1500)


@app.post("/api/draft")
def draft(n: Notes, request: Request) -> dict:
    seen = engine.redact(n.notes)
    if seen["blocked"]:
        return {**seen, "text": "", "draft": "", "source": "Nothing was sent to a model."}
    try:
        out = llm.chat(DRAFT_PROMPT, seen["text"], _visitor(request), max_tokens=130, timeout=60)
        # a model can still echo a detail; the same masking runs on the way out
        drafted = engine.redact(out["text"].strip())["text"]
        if engine.is_follow_up(drafted):
            return {**seen, "draft": drafted, "source": f"Drafted by a model: {out['label'] or out['tier']}"}
        source = "The model's answer was not a message to the student, so this is a fixed template."
    except llm.GatewayUnavailable:
        source = "No model answered, so this is a fixed template."
    return {**seen, "draft": engine.plain_follow_up(seen["text"]), "source": source}


class Concern(Plan):
    concern: str = Field(min_length=1, max_length=400)


@app.post("/api/concern")
def concern(c: Concern, request: Request) -> dict:
    plan = _plan(c)
    seen = engine.redact(c.concern)
    kept = ", ".join(s["name"].lower() for s in plan["steps"] if s["mode"] == "person")
    prompt = f"Workflow: {plan['name']}. Stays with people: {kept}.\nConcern: {seen['text']}"
    rejected: list[str] = []
    try:
        if seen["blocked"]:
            raise llm.GatewayUnavailable("sensitive")
        out = llm.chat(REPLY_PROMPT, prompt, _visitor(request), max_tokens=160, timeout=60)
        reply = out["text"].strip()
        checks = engine.check_reply(reply)
        if all(x["ok"] for x in checks):
            return {"reply": reply, "checks": checks, "rejected": [], "source": f"Drafted by a model: {out['label'] or out['tier']}"}
        rejected = [x["name"] for x in checks if not x["ok"]]
        source = "The model's draft failed a check, so this is the written fallback."
    except llm.GatewayUnavailable:
        source = "Nothing was sent to a model; this is the written fallback." if seen["blocked"] else "No model answered, so this is the written fallback."
    reply = engine.plain_reply(plan)
    return {"reply": reply, "checks": engine.check_reply(reply), "rejected": rejected, "source": source}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
