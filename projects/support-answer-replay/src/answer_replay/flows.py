"""The two flows that wait for a person. LangGraph keeps the place in each one in a checkpoint file."""
import sqlite3
from pathlib import Path
from typing import Any, TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from . import judge, llm, serve
from .answers import text_digest
from .models import Answer
from .search import LIMIT
from .store import Store

REVIEWER = "sample reviewer"


class RepairState(TypedDict, total=False):
    id: str
    answer: str
    build: str
    map_hash: str
    text_hash: str
    base_version: int
    repair: dict
    wording: str
    decision: str
    status: str
    message: str
    version: int


class AskState(TypedDict, total=False):
    question: str
    build: str
    facts: dict[str, str]
    asked: list[str]
    topic: str | None
    ranked: list[dict]
    picked_by: str
    reply: dict


def checkpoints(path: Path) -> SqliteSaver:
    saver = SqliteSaver(sqlite3.connect(path, check_same_thread=False, timeout=10))
    saver.setup()
    return saver


def current(store: Store, answer: str) -> tuple[Any, dict]:
    with store.read() as c:
        build = store.builds(c)[-1]["build"]
        versions = store.versions(c, answer)
        if not versions:
            raise KeyError(answer)
        return store.map(c, build), versions[-1]


def repair_graph(store: Store, saver: SqliteSaver, chat: llm.Chat | None, limit: int = LIMIT):
    def search(s: RepairState) -> RepairState:
        m, base = current(store, s["answer"])
        found = judge.draft(base["parsed"], m, limit)
        return {"build": m.build, "map_hash": m.digest(), "text_hash": base["text_hash"],
                "base_version": base["version"], "repair": found.model_dump(), "status": found.status,
                "message": found.message, "wording": ""}

    def word_and_walk(s: RepairState) -> RepairState:
        """Wording first, so that the text replayed here is the text that would be served."""
        with store.read() as c:
            m = store.map(c, s["build"])
            base = next(v for v in store.versions(c, s["answer"]) if v["version"] == s["base_version"])
        found = judge.Repair.model_validate(s["repair"])
        plain = judge.template(base["parsed"], m, found.controls)
        lines, by = llm.reword(chat, plain, found.controls, m)
        walked = judge.walk(found, base["parsed"], m, lines, limit=limit)
        return {"repair": walked.model_dump(), "status": "waiting" if walked.status == "walked" else walked.status,
                "message": walked.message, "wording": by}

    def approval(s: RepairState) -> RepairState:
        # Nothing may happen before this call: LangGraph runs the node again from the top when a person answers.
        return {"decision": interrupt({"id": s["id"], "build": s["build"], "map_hash": s["map_hash"]})}

    def publish(s: RepairState) -> RepairState:
        """Checks and writes in one transaction, so a build or a second approval cannot slip in between."""
        with store.write() as c:
            row = c.execute("SELECT status FROM repairs WHERE id = ?", (s["id"],)).fetchone()
            if row is None or row["status"] != "waiting":
                return {"status": "closed", "message": "This repair was already decided."}
            latest = store.builds(c)[-1]
            text = store.versions(c, s["answer"])[-1]["text_hash"]
            if latest["map_hash"] != s["map_hash"]:
                return {"status": "stale", "message":
                        f"Not approved: checked on {s['build']}, the current build is {latest['build']}."}
            if text != s["text_hash"]:
                return {"status": "stale", "message": "Not approved: the answer was changed after this check."}
            a = Answer.model_validate(s["repair"]["answer"])
            version = store.add_version(c, a, REVIEWER, s["build"], s["wording"], s["id"])
            for b in store.builds(c):
                m = store.map(c, b["build"])
                store.add_evidence(c, {"answer": a.id, "version": version, "text_hash": text_digest(a)}, m,
                                   judge.judge(a, m, limit, pictures=True))
            c.execute("UPDATE repairs SET status = 'approved' WHERE id = ?", (s["id"],))
            return {"status": "approved", "version": version, "message": f"Published as version {version}."}

    def reject(s: RepairState) -> RepairState:
        with store.write() as c:
            c.execute("UPDATE repairs SET status = 'rejected' WHERE id = ? AND status = 'waiting'", (s["id"],))
        return {"status": "rejected", "message": "Rejected. Nothing was published."}

    def close(s: RepairState) -> RepairState:
        with store.write() as c:
            c.execute("UPDATE repairs SET status = ? WHERE id = ? AND status = 'waiting'", (s["status"], s["id"]))
        return {}

    g = StateGraph(RepairState)
    for node in (search, word_and_walk, approval, publish, reject, close):
        g.add_node(node.__name__, node)
    g.add_edge(START, "search")
    g.add_conditional_edges("search", lambda s: "word_and_walk" if s["status"] == "drafted" else "close",
                            ["word_and_walk", "close"])
    g.add_conditional_edges("word_and_walk", lambda s: "approval" if s["status"] == "waiting" else "close",
                            ["approval", "close"])
    g.add_conditional_edges("approval", lambda s: {"approve": "publish", "redraft": "search"}.get(
        s["decision"], "reject"), ["publish", "search", "reject"])
    # A refused approval goes back to waiting, so the evidence and the place in the flow are kept.
    g.add_conditional_edges("publish", lambda s: "approval" if s["status"] == "stale" else END, ["approval", END])
    g.add_edge("reject", END)
    g.add_edge("close", END)
    return g.compile(checkpointer=saver)


def ask_graph(store: Store, saver: SqliteSaver, chat: llm.Chat | None):
    def find(s: AskState) -> AskState:
        ranked, by = serve.candidates(store, s["question"], s["build"]), "text search"
        five = ranked[:5]
        choice = llm.pick(chat, s["question"], [(x["answer"], x["title"]) for x in five]) if five else None
        if choice:
            by = "text search, then a model picked one of five"
            top = five[0]["score"]
            ranked = [{**x, "score": top} if x["answer"] == choice else {**x, "score": min(x["score"], top * .5)}
                      for x in ranked]
            ranked.sort(key=lambda x: -x["score"])
        return {"ranked": ranked, "picked_by": by}

    def decide(s: AskState) -> AskState:
        reply = serve.decide(store, s["build"], s["ranked"], s["facts"], s["asked"], s["topic"])
        reply.picked_by, reply.questions_asked = s["picked_by"], len(s["asked"])
        reply.candidates = s["ranked"][:5]
        return {"reply": reply.model_dump()}

    def ask(s: AskState) -> AskState:
        fact = s["reply"]["question"]["fact"]
        given: dict[str, str] = interrupt(s["reply"]["question"])
        facts = {**s["facts"], **{k: v for k, v in given.items() if k != serve.TOPIC}}
        topic = given.get(serve.TOPIC)
        return {"facts": facts, "asked": [*s["asked"], fact], "topic": s["topic"] or (
            topic if topic != serve.UNKNOWN else None)}

    def record(s: AskState) -> AskState:
        if s["reply"]["status"] != "steps":
            store.add_gap(s["question"], s["build"], s["reply"]["message"])
        return {}

    g = StateGraph(AskState)
    for node in (find, decide, ask, record):
        g.add_node(node.__name__, node)
    g.add_edge(START, "find")
    g.add_edge("find", "decide")
    g.add_conditional_edges("decide", lambda s: "ask" if s["reply"]["status"] == "question" else "record",
                            ["ask", "record"])
    g.add_edge("ask", "decide")
    g.add_edge("record", END)
    return g.compile(checkpointer=saver)


def place(thread: str) -> dict:
    return {"configurable": {"thread_id": thread}}


def advance(graph, thread: str, value: dict | Command) -> dict:
    return graph.invoke(value, place(thread))


def state(graph, thread: str) -> dict:
    return graph.get_state(place(thread)).values
