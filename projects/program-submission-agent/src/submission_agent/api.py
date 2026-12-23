import hashlib
import json
import threading
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from . import agent, data, evals, model

app = FastAPI(title="Program submission agent")
PAGE = Path(__file__).with_name("index.html")
LOCK = threading.Lock()
STATE = {}


def reset():
    STATE.clear()
    STATE.update(live="v2", runs={}, corrections={}, written={}, audit=[])


reset()


def log(actor, action, detail):
    previous = STATE["audit"][-1]["hash"] if STATE["audit"] else "0" * 64
    entry = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "actor": actor,
             "action": action, "detail": detail}
    entry["hash"] = hashlib.sha256((previous + json.dumps(entry, sort_keys=True)).encode()).hexdigest()
    STATE["audit"].append(entry)


def chain_ok(entries):
    previous = "0" * 64
    for item in entries:
        body = {k: v for k, v in item.items() if k != "hash"}
        previous = hashlib.sha256((previous + json.dumps(body, sort_keys=True)).encode()).hexdigest()
        if previous != item["hash"]:
            return False
    return True


def find(submission_id):
    for submission in data.SUBMISSIONS:
        if submission["id"] == submission_id:
            return submission
    raise HTTPException(404, "No such submission.")


def process(submission_id):
    result = agent.run(find(submission_id), STATE["live"], STATE["corrections"].get(submission_id))
    STATE["runs"][submission_id] = result
    log("agent", "ran workflow", f"{submission_id}: {result['recommendation']} (prompt {result['prompt']})")
    return result


def view(submission_id):
    result = STATE["runs"].get(submission_id) or process(submission_id)
    return {**result, "written": STATE["written"].get(submission_id)}


class Correction(BaseModel):
    field: str
    value: str = Field(min_length=1, max_length=80)


class Approval(BaseModel):
    role: str = Field(pattern="^(assistant|underwriter|senior underwriter)$")


class Version(BaseModel):
    version: str = Field(pattern="^(v1|v2)$")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE.read_text()


@app.get("/api/queue")
def queue():
    with LOCK:
        rows = []
        for submission in data.SUBMISSIONS:
            result = view(submission["id"])
            rows.append({"id": submission["id"], "insured": submission["insured"],
                         "recommendation": result["recommendation"], "written": bool(result["written"])})
        return {"live": STATE["live"], "submissions": rows}


@app.get("/api/submissions/{submission_id}")
def get_submission(submission_id: str):
    with LOCK:
        return view(submission_id)


@app.post("/api/submissions/{submission_id}/corrections")
def correct(submission_id: str, body: Correction):
    with LOCK:
        find(submission_id)
        if submission_id in STATE["written"]:
            raise HTTPException(409, "Already written to the policy system.")
        if body.field not in model.FIELDS:
            raise HTTPException(422, "Unknown field.")
        value = model.normalize(body.field, body.value)
        if value is None or (body.field in model.MONEY | {"years"} and not value.isdigit()):
            raise HTTPException(422, "Enter a number, for example 4,500,000.")
        STATE["corrections"].setdefault(submission_id, {})[body.field] = value
        log("underwriter", "corrected a field", f"{submission_id}: {body.field} = {value}")
        process(submission_id)
        return view(submission_id)


@app.post("/api/submissions/{submission_id}/approve")
def approve(submission_id: str, body: Approval):
    with LOCK:
        result = view(submission_id)
        if result["written"]:
            return result
        recommendation = result["recommendation"]
        if body.role == "assistant":
            log(body.role, "was refused", f"{submission_id}: no authority to write")
            raise HTTPException(403, "An assistant cannot write to the policy system.")
        if recommendation == "need information":
            raise HTTPException(409, "Blocked: fill the missing or unsupported fields first.")
        if recommendation == "refer" and body.role != "senior underwriter":
            log(body.role, "was refused", f"{submission_id}: referral needs a senior underwriter")
            raise HTTPException(403, "This is a referral. Only a senior underwriter can accept it.")
        status = {"quote": "ready to quote", "refer": "quote with referral approval",
                  "decline": "declined"}[recommendation]
        STATE["written"][submission_id] = {"number": f"SUB-2027-{len(STATE['written']) + 1:04d}",
                                           "status": status, "by": body.role}
        log(body.role, "wrote to policy system", f"{submission_id}: {status}")
        return view(submission_id)


@app.post("/api/evals")
def run_eval(body: Version):
    with LOCK:
        candidate = evals.evaluate(body.version, STATE["corrections"])
        live = evals.evaluate(STATE["live"], STATE["corrections"])
        return {"candidate": candidate, "live": live, "failures": evals.gate(candidate, live),
                "prompt": model.PROMPTS[body.version]}


@app.post("/api/release")
def release(body: Version):
    with LOCK:
        failures = evals.gate(evals.evaluate(body.version, STATE["corrections"]),
                              evals.evaluate(STATE["live"], STATE["corrections"]))
        if failures:
            log("release gate", "blocked a release", f"prompt {body.version}: {'; '.join(failures)}")
            raise HTTPException(409, f"Release blocked: {' and '.join(failures)}.")
        STATE["live"] = body.version
        STATE["runs"].clear()
        log("release gate", "released", f"prompt {body.version}")
        return {"live": body.version}


@app.get("/api/audit")
def audit():
    with LOCK:
        return {"intact": chain_ok(STATE["audit"]), "entries": STATE["audit"][-30:][::-1]}


@app.post("/api/reset")
def reset_demo():
    with LOCK:
        reset()
        return {"status": "reset"}
