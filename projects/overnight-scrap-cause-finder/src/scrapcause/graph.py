"""read, write, check, propose, stop for the yes, then look again and write."""
from contextlib import closing
from datetime import UTC, datetime
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from . import model, rules
from .checks import SPEED_CAUSES, check_answer
from .formula import wall_from
from .gather import NAMES, gather, plant_time
from .store import connect
from .write import write_puller

CHANGED = "The line has changed since you were asked. Ask again."
MAX_AGE_MINUTES = 30  # a house rule of this demo


class State(TypedDict, total=False):
    sid: str
    case: str
    missing: str | None
    forced: dict | None
    token: str
    view: dict
    proposal: dict | None
    decision: dict
    outcome: dict


def now() -> float:
    return datetime.now(UTC).timestamp()


def _source(x: dict) -> dict:
    name = NAMES[x["record"]] + (f" {x['doc'][0]} revision {x['doc'][1]}" if x.get("doc") else "")
    return {"record": name, "line": x["line_no"], "time": x["when"], "text": x["text"], "flagged": x["flagged"]}


def answer_node(state: State, config) -> State:
    db = config["configurable"]["db"]
    g = gather(db, state["case"], state["missing"])
    if state.get("forced"):
        said = {"answer": state["forced"], "source": "test", "model": None, "tokens_in": 0, "tokens_out": 0,
                "date": None}
    else:
        said = model.answer(g, live=state["case"] == "C01")
    checked = check_answer(said.pop("answer"), g)
    f = g.facts
    used = {c for s in checked["sentences"] for c in s["cites"]}
    physics = next((x["text"] for x in g.sent if x["record"] == "calc"), None)
    if physics and not f.get("released") and f["speed_now"] == f["speed_before"]:
        physics = (f"The puller ran at {f['speed_now']:.1f} m/min before and after the rise, and the log reads a wall "
                   f"of {f['wall_after']:.3f} mm. Without the released speed the formula cannot say what it should be.")
    refused = [_source(x) for x in g.read if x["flagged"]]
    surprise = None
    if f.get("wall_after", 0) > f.get("wall_ordered", 9) + 0.01 and checked["cause"] in SPEED_CAUSES:
        surprise = ("The diameter gauge stayed green all night, because the sizing tank holds the outside; "
                    "only the wall measurement shows it.")
    view = {
        "missing": state["missing"], "cause": checked["cause"],
        "headline": f"Cause: {rules.PLAIN[checked['cause']]}." if checked["cause"] in rules.PLAIN
        else "Cause not settled.",
        "sentences": checked["sentences"], "gap": checked["missing"], "surprise": surprise, "refused": refused,
        "sources": {x["id"]: _source(x) for x in g.sent if x["id"] in used},
        "physics": physics,
        "model": said, "lines_read": len(g.read), "lines_sent": len(g.sent),
        "log_lines_read": sum(x["record"] == "log" for x in g.read),
        "log_lines_sent": sum(x["record"] == "log" for x in g.sent),
        "sent_ids": [x["id"] for x in g.sent],
    }
    with closing(connect(db)) as con:
        row = con.execute("SELECT puller FROM machine WHERE sid=? AND case_id=?",
                          (state["sid"], state["case"])).fetchone()
    proposal = None
    if (checked["cause"] in SPEED_CAUSES and checked["change"] == "puller_speed" and g.procedure
            and (row[0] if row else f["speed_now"]) != g.procedure.speed):
        proposal = {
            "token": state["token"], "from": f["speed_now"], "to": g.procedure.speed, "band": list(f["band"]),
            "order": f["order"], "revision": g.procedure.rev, "made_at": now(),
            "predicted_wall": round(wall_from(2.0, f["amount"], g.procedure.speed), 3),
            "text": f"Puller speed on Line 4: {f['speed_now']:.1f} to {g.procedure.speed:.1f} meters a minute",
            "rise": plant_time(f["rise_at"]),
        }
        with closing(connect(db)) as con, con:
            con.execute("INSERT OR IGNORE INTO machine VALUES(?,?,?,?,?,0,0)",
                        (state["sid"], state["case"], f["speed_now"], f["order"], g.procedure.rev))
    return {"view": view, "proposal": proposal}


def ask_node(state: State) -> State:
    # Runs again from its first line on resume, so nothing with an effect stands here.
    return {"decision": interrupt({"proposal": state["proposal"]["text"]})}


def apply_node(state: State, config) -> State:
    db, p, sid, case = config["configurable"]["db"], state["proposal"], state["sid"], state["case"]
    if not state["decision"]["yes"]:
        return {"outcome": {"written": False, "message": "Kept your No. Nothing changed."}}
    with closing(connect(db)) as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT puller,order_id,revision,asked_ago FROM machine WHERE sid=? AND case_id=?",
                          (sid, case)).fetchone()
        age = (now() - p["made_at"]) / 60 + (row[3] if row else 0)
        used = con.execute("SELECT 1 FROM used WHERE token=?", (p["token"],)).fetchone()
        if not row or used or row[:3] != (p["from"], p["order"], p["revision"]) or age > MAX_AGE_MINUTES:
            con.rollback()
            return {"outcome": {"written": False, "message": CHANGED}}
        con.execute("INSERT INTO used VALUES(?)", (p["token"],))
        back = write_puller(db, sid, p["to"], released=p["to"], band=tuple(p["band"]), case=case, con=con)
        con.commit()
    return {"outcome": {
        "written": True, "read_back": back, "predicted_wall": p["predicted_wall"],
        "message": f"Written to the simulated machine and read back: {back:.1f} m/min. "
                   f"Predicted wall: {p['predicted_wall']:.2f} mm (simulated machine, predicted wall)."}}


def build(checkpointer):
    graph = StateGraph(State)
    graph.add_node("answer", answer_node)
    graph.add_node("ask", ask_node)
    graph.add_node("apply", apply_node)
    graph.add_edge(START, "answer")
    graph.add_conditional_edges("answer", lambda s: "ask" if s["proposal"] else END, ["ask", END])
    graph.add_edge("ask", "apply")
    graph.add_edge("apply", END)
    return graph.compile(checkpointer=checkpointer)
