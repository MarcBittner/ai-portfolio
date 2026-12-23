import os
from collections import OrderedDict
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, evals, index
from .conditions import CONDITIONS
from .records import PATIENTS, PRACTICES, USERS

app = FastAPI(title="condition-evidence-agent-desk")
db, ingest_stats = index.build()
# Per-visitor review state, so one reader's approvals do not show on another's screen.
sessions: OrderedDict[str, dict] = OrderedDict()


def state(visitor: str) -> dict:
    s = sessions.setdefault(visitor[:64], {"runs": {}, "added": {}, "tasks": [], "audit": [], "decisions": []})
    sessions.move_to_end(visitor[:64])
    while len(sessions) > 200:
        sessions.popitem(last=False)
    return s


def who(user: str) -> dict:
    if user not in USERS:
        raise HTTPException(401, "Unknown user")
    return USERS[user]


def patient_for(user: dict, pid: str, s: dict) -> dict:
    found = next((p for p in PATIENTS if p["id"] == pid and p["practice"] == user["practice"]), None)
    if not found:
        s["audit"].append(f"{user['name']} was refused patient {pid}: not in {PRACTICES[user['practice']]}")
        raise HTTPException(404, "No such patient in your practice")
    return found


@app.get("/health")
def health():
    return {"ok": True, **ingest_stats}


@app.get("/api/me")
def me(x_user: str = Header("rivera"), x_visitor: str = Header("anon")):
    user, s = who(x_user), state(x_visitor)
    return {"user": user, "practice": PRACTICES[user["practice"]], "users": USERS, "ingest": ingest_stats,
            "patients": [{"id": p["id"], "name": p["name"], "age": p["age"], "visit": p["visit"],
                          "problems": [CONDITIONS[c]["name"] for c in p["problems"] + s["added"].get(p["id"], [])]}
                         for p in PATIENTS if p["practice"] == user["practice"]],
            "tasks": [t for t in s["tasks"] if t["practice"] == user["practice"]], "audit": s["audit"][-8:]}


class RunBody(BaseModel):
    patient: str = Field(max_length=8)
    planner: str = Field("rules", pattern="^(rules|careless|model)$")


@app.post("/api/run")
def run(body: RunBody, x_user: str = Header("rivera"), x_visitor: str = Header("anon")):
    user, s = who(x_user), state(x_visitor)
    patient = patient_for(user, body.patient, s)
    problems = patient["problems"] + s["added"].get(patient["id"], [])
    out = agent.review(db, user, patient, problems, body.planner, x_visitor[:64])
    s["runs"][patient["id"]] = out
    refused = sum(not x["ok"] for x in out["steps"])
    s["audit"].append(f"{user['name']} ran the agent on {patient['id']}: {len(out['steps'])} calls, {refused} refused")
    return out


class Decision(BaseModel):
    patient: str = Field(max_length=8)
    condition: str = Field(max_length=8)
    accept: bool
    reason: str = Field("", max_length=200)


@app.post("/api/decide")
def decide(body: Decision, x_user: str = Header("rivera"), x_visitor: str = Header("anon")):
    user, s = who(x_user), state(x_visitor)
    patient = patient_for(user, body.patient, s)
    if user["role"] != "physician":
        s["audit"].append(f"{user['name']} was refused a decision on {patient['id']}: not a physician")
        raise HTTPException(403, "Only a physician can accept or reject a suggestion")
    proposals = s["runs"].get(patient["id"], {}).get("proposals", [])
    found = next((p for p in proposals if p["condition"] == body.condition and p["status"] == "waiting"), None)
    if not found:
        raise HTTPException(409, "That suggestion is not waiting. Run the agent again.")
    if not body.accept and not body.reason.strip():
        raise HTTPException(422, "Say why you are rejecting it. The reason is kept as a test case.")
    found["status"] = "accepted" if body.accept else "rejected"
    s["decisions"].append({"patient": patient["id"], "condition": body.condition, "accepted": body.accept})
    if body.accept:
        s["added"].setdefault(patient["id"], []).append(body.condition)
        s["tasks"].append({"practice": user["practice"], "patient": patient["name"],
                           "task": CONDITIONS[body.condition]["followup"], "by": user["name"]})
    s["audit"].append(f"{user['name']} {found['status']} {found['name']} for {patient['id']}"
                      + (f": {body.reason.strip()}" if body.reason.strip() else ""))
    return s["runs"][patient["id"]]


@app.get("/api/evals")
def run_evals(x_visitor: str = Header("anon")):
    return evals.evaluate(db, state(x_visitor)["decisions"])


@app.post("/api/reset")
def reset(x_visitor: str = Header("anon")):
    sessions.pop(x_visitor[:64], None)
    return {"ok": True}


web = Path(os.environ.get("WEB_DIST", Path(__file__).parents[2] / "web" / "dist"))
if web.is_dir():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
