"""The check call as a LangGraph graph. State is checkpointed in PostgreSQL, so a call can wait
for the carrier or a person, and a failed step resumes without repeating the ones before it."""
import time
from datetime import datetime
from typing import TypedDict

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from checkcall import checks, db, reader

MAX_ASKS = 2


class ShipperDown(RuntimeError):
    pass


class State(TypedDict, total=False):
    call_id: int
    load_id: str
    question: str
    reply: str
    asks: int
    city: str
    eta: str
    said_load: str
    checks: list
    why: str
    outcome: str


def log(state: State, step: str, detail: str, started: float, ok: bool = True) -> None:
    with db.connect() as c:
        c.execute("INSERT INTO events (call_id, step, ok, detail, ms) VALUES (%s,%s,%s,%s,%s)",
                  (state["call_id"], step, ok, detail, int((time.monotonic() - started) * 1000)))


def get_load(load_id: str) -> dict:
    with db.connect() as c:
        return c.execute("SELECT * FROM loads WHERE id = %s", (load_id,)).fetchone()


def call_carrier(state: State) -> dict:
    reply = interrupt({"kind": "reply", "question": state["question"]})
    log(state, "call_carrier", f"Asked: {state['question']} Heard: {reply}", time.monotonic())
    return {"reply": reply, "asks": state.get("asks", 0) + 1}


def read_reply(state: State) -> dict:
    started = time.monotonic()
    load = get_load(state["load_id"])
    got, source = reader.read(state["reply"], db.NOW, load["destination"])
    out = {"city": got["city"] or state.get("city", ""),
           "eta": got["eta"].isoformat() if got["eta"] else state.get("eta", ""),
           "said_load": got["load"] or state.get("said_load", "")}
    log(state, "read_reply", f"Read by {source}: city={out['city'] or '?'}, eta={out['eta'][:16] or '?'}", started)
    missing = [q for key, q in (("city", "Where is the truck right now?"),
                                ("eta", f"What time do you expect to deliver in {load['destination']}?")) if not out[key]]
    out["question"] = f"Thanks {load['dispatcher']}. " + " ".join(missing) if missing else ""
    out["why"] = "The carrier did not give a location and an ETA after two asks." if missing else ""
    return out


def after_read(state: State) -> str:
    if not state["question"]:
        return "check"
    return "call_carrier" if state["asks"] < MAX_ASKS else "review"


def check(state: State) -> dict:
    started = time.monotonic()
    results = checks.run(get_load(state["load_id"]), state["city"], datetime.fromisoformat(state["eta"]),
                         state.get("said_load", ""), db.NOW)
    failed = [r for r in results if not r["ok"]]
    why = "; ".join(f"{r['name']} failed: {r['detail']}" for r in failed)
    log(state, "check", why or "All checks passed", started, not failed)
    return {"checks": results, "why": why}


def after_check(state: State) -> str:
    return "review" if state["why"] else "save"


def review(state: State) -> dict:
    approve = interrupt({"kind": "review", "why": state["why"], "can_approve": bool(state.get("city") and state.get("eta"))})
    log(state, "review", "A person approved the update" if approve else "A person closed it with no change",
        time.monotonic())
    return {"outcome": "approved" if approve else "Closed by a person. The load was not changed."}


def after_review(state: State) -> str:
    return "save" if state["outcome"] == "approved" else END


def save(state: State) -> dict:
    started = time.monotonic()
    eta = datetime.fromisoformat(state["eta"])
    with db.connect() as c:
        late = eta > get_load(state["load_id"])["appointment"]
        status = "Running late" if late else "On time"
        c.execute("UPDATE loads SET last_city = %s, last_seen = %s, eta = %s, status = %s WHERE id = %s",
                  (state["city"], db.NOW, eta, status, state["load_id"]))
    log(state, "save", f"Load updated: {state['city']}, {status.lower()}", started)
    return {}


def send_update(state: State) -> dict:
    started = time.monotonic()
    with db.connect() as c:
        if c.execute("SELECT shipper_down FROM calls WHERE id = %s", (state["call_id"],)).fetchone()["shipper_down"]:
            log(state, "send_update", "Shipper system answered 503. Call state is saved.", started, False)
            raise ShipperDown()
        c.execute("INSERT INTO shipper_updates (call_id, load_id, city, eta) VALUES (%s,%s,%s,%s) "
                  "ON CONFLICT (call_id) DO NOTHING", (state["call_id"], state["load_id"], state["city"], state["eta"]))
    log(state, "send_update", "Shipper system accepted the update", started)
    return {"outcome": "Load updated and the shipper told."}


def build(saver):
    g = StateGraph(State)
    for node in (call_carrier, read_reply, check, review, save, send_update):
        g.add_node(node.__name__, node)
    g.add_edge(START, "call_carrier")
    g.add_edge("call_carrier", "read_reply")
    g.add_conditional_edges("read_reply", after_read, ["check", "call_carrier", "review"])
    g.add_conditional_edges("check", after_check, ["review", "save"])
    g.add_conditional_edges("review", after_review, ["save", END])
    g.add_edge("save", "send_update")
    g.add_edge("send_update", END)
    return g.compile(checkpointer=saver)


def setup() -> None:
    db.reset()
    with db.connect() as c:
        PostgresSaver(c).setup()


def config(call_id: int) -> dict:
    return {"configurable": {"thread_id": str(call_id)}}


def step(call_id: int, value) -> None:
    with db.connect() as c:
        try:
            build(PostgresSaver(c)).invoke(value, config(call_id))
        except ShipperDown:
            pass


def start(load_id: str, shipper_down: bool) -> int:
    load = get_load(load_id)
    with db.connect() as c:
        call_id = c.execute("INSERT INTO calls (load_id, shipper_down) VALUES (%s,%s) RETURNING id",
                            (load_id, shipper_down)).fetchone()["id"]
    question = (f"Hi {load['dispatcher']}, calling about load {load_id} to {load['destination']}. "
                "Where is the truck now, and when will it deliver?")
    step(call_id, {"call_id": call_id, "load_id": load_id, "question": question})
    return call_id


def view(call_id: int) -> dict | None:
    with db.connect() as c:
        call = c.execute("SELECT * FROM calls WHERE id = %s", (call_id,)).fetchone()
        if not call:
            return None
        trace = c.execute("SELECT step, ok, detail, ms FROM events WHERE call_id = %s ORDER BY id", (call_id,)).fetchall()
        sent = c.execute("SELECT count(*) AS n FROM shipper_updates WHERE call_id = %s", (call_id,)).fetchone()["n"]
        snap = build(PostgresSaver(c)).get_state(config(call_id))
    waiting = next((i.value for t in snap.tasks for i in t.interrupts), None)
    phase = waiting["kind"] if waiting else "failed" if snap.next else "done"
    s = snap.values
    return {"id": call_id, "load_id": call["load_id"], "phase": phase, "waiting": waiting, "trace": trace,
            "failed_step": snap.next[0] if phase == "failed" else "", "checks": s.get("checks", []),
            "city": s.get("city", ""), "eta": s.get("eta", ""), "asks": s.get("asks", 0),
            "outcome": s.get("outcome", "") if phase == "done" else "", "sent": sent}


def reply(call_id: int, text: str) -> None:
    step(call_id, Command(resume=text))


def decide(call_id: int, approve: bool) -> None:
    step(call_id, Command(resume=approve))


def retry(call_id: int) -> None:
    with db.connect() as c:
        c.execute("UPDATE calls SET shipper_down = false WHERE id = %s", (call_id,))
    step(call_id, None)
