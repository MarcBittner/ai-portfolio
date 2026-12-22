import threading
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import agents, rules
from .cases import CASES

app = FastAPI(title="Intrusion replay triage gate")
BY_ID = {c["id"]: c for c in CASES}
lock = threading.Lock()


def fresh():
    return {"trusted": None, "replays": {}, "answers": {}, "done": {}, "checks": {}, "log": []}


state = fresh()


class AgentBody(BaseModel):
    agent: str


class ActionBody(BaseModel):
    approver: str = ""


def pick_case(case_id):
    if case_id not in BY_ID:
        raise HTTPException(404, "No such finding")
    return BY_ID[case_id]


def pick_agent(name):
    agent = agents.available().get(name)
    if not agent:
        raise HTTPException(404, "No such agent version")
    return agent


def record(case_id, who, what):
    state["log"].append({"finding": case_id, "who": who, "what": what})


def detail(case):
    cid = case["id"]
    return {**agents.view(case), "actions": case["actions"], "answer": state["answers"].get(cid),
            "done": state["done"].get(cid, []), "check": state["checks"].get(cid),
            "log": [entry for entry in state["log"] if entry["finding"] == cid]}


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/state")
def overview():
    return {"agents": list(agents.available()), "trusted": state["trusted"],
            "findings": [{"id": c["id"], "title": c["title"], "area": c["area"],
                          "verdict": (state["answers"].get(c["id"]) or {}).get("verdict")} for c in CASES]}


@app.get("/api/findings/{case_id}")
def finding(case_id: str):
    return detail(pick_case(case_id))


@app.post("/api/findings/{case_id}/investigate")
def investigate(case_id: str, body: AgentBody):
    case, agent = pick_case(case_id), pick_agent(body.agent)
    answer = agent(agents.view(case))
    with lock:
        answer = {**answer, "agent": body.agent, "unsupported": rules.unsupported(case, answer)}
        state["answers"][case_id] = answer
        record(case_id, body.agent, "verdict: " + answer["verdict"])
        done = state["done"].setdefault(case_id, [])
        for action in case["actions"]:
            if action["id"] not in done and rules.may_auto_run(action, answer, case, state["trusted"] == body.agent):
                done.append(action["id"])
                record(case_id, body.agent, action["label"] + " (run by the agent)")
        return detail(case)


@app.post("/api/findings/{case_id}/actions/{action_id}")
def run_action(case_id: str, action_id: str, body: ActionBody):
    case = pick_case(case_id)
    action = next((a for a in case["actions"] if a["id"] == action_id), None)
    if not action:
        raise HTTPException(404, "No such action")
    if action["tier"] == rules.SIRT_ONLY:
        raise HTTPException(403, "Destroys evidence or cannot be undone: the incident response team decides this.")
    with lock:
        answer = state["answers"].get(case_id)
        if not answer or answer["verdict"] != "threat":
            raise HTTPException(409, "Containment needs an investigation that concluded 'threat'.")
        if not body.approver.strip():
            raise HTTPException(422, "Type your name in 'Approver' first.")
        done = state["done"].setdefault(case_id, [])
        if action_id not in done:
            done.append(action_id)
            state["checks"].pop(case_id, None)
            record(case_id, body.approver.strip()[:40], action["label"])
        return detail(case)


@app.post("/api/findings/{case_id}/verify")
def check_containment(case_id: str):
    case = pick_case(case_id)
    if not case["paths"]:
        raise HTTPException(409, "This finding has no access path to check.")
    with lock:
        check = rules.verify(case, state["done"].get(case_id, []))
        state["checks"][case_id] = check
        record(case_id, "verifier", "contained" if check["contained"]
               else "NOT contained: " + ", ".join(check["still_open"]))
        return detail(case)


@app.get("/api/findings/{case_id}/handoff")
def handoff(case_id: str):
    case = pick_case(case_id)
    answer = state["answers"].get(case_id)
    if not answer:
        raise HTTPException(409, "Investigate the finding first.")
    lines = [f"{case['id']} {case['title']}", f"Verdict: {answer['verdict']} ({answer['agent']})",
             "Why: " + answer["why"], "Evidence:"]
    lines += [f"  {e['source']} {e['actor']} {e['action']} {e['target']} x{e['count']}"
              for e in case["events"] if e["id"] in answer["cited"]] or ["  none cited"]
    lines.append("Not collected: " + (", ".join(case["missing"]) or "nothing"))
    lines.append("Actions and checks:")
    lines += ["  {}: {}".format(x["who"], x["what"]) for x in state["log"] if x["finding"] == case_id]
    return {"text": "\n".join(lines)}


@app.post("/api/replay")
def run_replay(body: AgentBody):
    agent = pick_agent(body.agent)
    scored = rules.replay(CASES, agent)
    analyst = rules.baseline(CASES)
    reasons = rules.gate(scored["total"], analyst)
    with lock:
        state["replays"][body.agent] = {**scored, "analyst": analyst, "reasons": reasons}
        if reasons and state["trusted"] == body.agent:
            state["trusted"] = None
    return {"agent": body.agent, **state["replays"][body.agent]}


@app.post("/api/promote")
def promote(body: AgentBody):
    pick_agent(body.agent)
    with lock:
        last = state["replays"].get(body.agent)
        if not last:
            raise HTTPException(409, "Run the replay for this version first.")
        if last["reasons"]:
            raise HTTPException(409, "Blocked. " + " ".join(last["reasons"]))
        state["trusted"] = body.agent
    return {"trusted": body.agent}


@app.post("/api/rollback")
def rollback():
    with lock:
        state["trusted"] = None
    return {"trusted": None}


@app.get("/api/roadmap")
def coverage():
    name = state["trusted"] or "triage-v2"
    return {"agent": name, "rows": rules.roadmap(CASES, rules.replay(CASES, pick_agent(name)))}


@app.post("/api/reset")
def reset():
    with lock:
        state.clear()
        state.update(fresh())
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
