from collections import OrderedDict
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import evidence, llm
from .blocks import ParseError, parse
from .evaluate import run as run_eval
from .gate import apply_fixes, check_proposal, diff, scan, verdict
from .samples import SAMPLES

app = FastAPI(title="cloud-posture-pr-gate")
STATIC = Path(__file__).parent / "static"
LEDGERS: OrderedDict[str, list[dict]] = OrderedDict()
MODEL_CALLS: OrderedDict[str, int] = OrderedDict()
MAX_SESSIONS, MAX_RECORDS, MAX_MODEL_CALLS = 300, 200, 16


class Change(BaseModel):
    sample: str = ""
    files: dict[str, str] = Field(default_factory=dict)


class Ask(Change):
    rule: str
    address: str


def resolve(c: Change) -> tuple[str, dict, dict]:
    sample = SAMPLES.get(c.sample)
    files = c.files or (sample["files"] if sample else {})
    if not files:
        raise HTTPException(400, "send a sample id or files")
    if len(files) > 8 or sum(map(len, files.values())) > 20_000:
        raise HTTPException(413, "change too large for the demo")
    if not sample:
        title = "Your change"
    elif files == sample["files"]:
        title = sample["title"]
    else:
        title = f"{sample['title']} (edited)"
    return title, files, sample["usage"] if sample else {}


def ledger(session: str) -> list[dict]:
    if session not in LEDGERS:
        LEDGERS[session] = []
        while len(LEDGERS) > MAX_SESSIONS:
            LEDGERS.popitem(last=False)
    return LEDGERS[session]


def safe(fn, *args):
    try:
        return fn(*args)
    except ParseError as e:
        raise HTTPException(422, f"Gate fails closed: {e}") from e
    except (AttributeError, TypeError, ValueError, RecursionError) as e:
        raise HTTPException(422, "Gate fails closed: the file could not be read") from e


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/samples")
def samples():
    return [{"id": k, "title": v["title"], "files": v["files"]}
            for k, v in SAMPLES.items()]


@app.post("/api/gate")
def gate(c: Change, x_session: str = Header("anon", max_length=64)):
    title, files, usage = resolve(c)
    findings = safe(scan, files, usage)
    result = verdict(findings)
    book = ledger(x_session)
    if len(book) >= MAX_RECORDS:
        raise HTTPException(429, "evidence log is full for this session")
    entry = evidence.record(book, title, files, findings, result)
    return {"title": title, "verdict": result,
            "findings": [asdict(f) for f in findings], "record": entry}


@app.post("/api/fix")
def fix(c: Change):
    _, files, usage = resolve(c)
    patched = safe(apply_fixes, files, usage)
    return {"files": patched,
            "left": [asdict(f) for f in safe(scan, patched, usage)]}


def spend(session: str) -> None:
    MODEL_CALLS[session] = MODEL_CALLS.get(session, 0) + 1
    while len(MODEL_CALLS) > MAX_SESSIONS:
        MODEL_CALLS.popitem(last=False)
    if MODEL_CALLS[session] > MAX_MODEL_CALLS:
        raise HTTPException(429, "model call limit reached for this session")


def target(a: Ask):
    _, files, usage = resolve(a)
    findings = safe(scan, files, usage)
    found = next((f for f in findings
                  if f.rule == a.rule and f.address == a.address), None)
    if not found:
        raise HTTPException(404, "no such finding")
    block = next(b for b in parse(files) if b.address == a.address)
    return files, usage, found, block


@app.post("/api/explain")
def explain(a: Ask, x_session: str = Header("anon", max_length=64)):
    _, _, found, _ = target(a)
    spend(x_session)
    m = llm.chat(llm.NOTE_SYSTEM, f"Problem: {found.title}. Resource: {found.address}.",
                 x_session, 90)
    bad = llm.bad_note(m["text"])
    return {"text": found.why if bad else m["text"],
            "source": "built-in" if bad else "model",
            "tier": m["tier"], "label": m["label"], "rejected": bad if m["text"] else ""}


@app.post("/api/model-fix")
def model_fix(a: Ask, x_session: str = Header("anon", max_length=64)):
    files, usage, found, block = target(a)
    spend(x_session)
    ask = f"Problem: {found.title}. {found.why}\n"
    if found.rule == "IAM-WIDE" and a.address in usage:
        ask += f"The role only ever used: {usage[a.address]}\n"
    m = llm.chat(llm.FIX_SYSTEM, ask + f"Block:\n{block.text}", x_session, 300)
    if not m["text"]:
        return {"accepted": False, "reason": m["label"], "diff": "", **m}
    proposal = llm.strip_fence(m["text"])
    ok, reason = check_proposal(files, a.address, a.rule, proposal, usage)
    return {"accepted": ok, "reason": reason, "diff": diff(block, proposal),
            "tier": m["tier"], "label": m["label"]}


@app.get("/api/evidence")
def get_evidence(x_session: str = Header("anon", max_length=64)):
    book = LEDGERS.get(x_session, [])
    ok, message = evidence.verify(book)
    return {"records": book, "controls": evidence.summary(book),
            "intact": ok, "message": message}


@app.post("/api/evidence/tamper-test")
def tamper(x_session: str = Header("anon", max_length=64)):
    """Edit a copy of the log the way someone hiding a failure would."""
    book = LEDGERS.get(x_session, [])
    if not book:
        raise HTTPException(400, "run the gate first")
    copy = [dict(e) for e in book]
    i = next((n for n, e in enumerate(copy) if e["verdict"] == "fail"), 0)
    copy[i]["verdict"] = "pass" if copy[i]["verdict"] == "fail" else "fail"
    ok, message = evidence.verify(copy)
    return {"intact": ok, "message": message}


@app.get("/api/eval")
def eval_report():
    return run_eval()
