"""LangGraph pipeline: retrieve, three specialist agents in parallel, causal synthesis, quality gate, human review."""
import operator
import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from iei import data, gate, graphstore, llm, retrieval

INCIDENTS = {i["id"]: i for i in data.INCIDENTS}


class State(TypedDict, total=False):
    incident: str
    mode: str
    use_model: bool
    visitor: str
    hits: list[dict]
    loops: int
    timeline: list[dict]
    findings: list[dict]
    history: list[dict]
    threads: list[dict]
    model_note: str
    decisions: dict
    report: str
    trace: Annotated[list[dict], operator.add]


def _span(step: str, t0: float, tools: list[dict], note: str) -> list[dict]:
    return [{"step": step, "ms": round((time.perf_counter() - t0) * 1000, 1), "tools": tools, "note": note}]


def _tool(name: str, args: str, results: int) -> dict:
    return {"tool": name, "args": args, "results": results}


def _docs(state: State) -> list[dict]:
    return [retrieval.BY_ID[h["id"]] for h in state["hits"]]


def retrieve(state: State) -> dict:
    t0 = time.perf_counter()
    inc = INCIDENTS[state["incident"]]
    query = f"{inc['title']}. {inc['report']}"
    hits = retrieval.search(inc["id"], query, state["mode"])
    tools = [_tool("search_evidence", f"mode={state['mode']}", len(hits))]
    if state["mode"] == "hybrid+graph":
        tools.append(_tool("graph_query", "required controls and linked records (Cypher)", sum(h["via"] == "graph" for h in hits)))
    return {"hits": hits, "loops": 0, "trace": _span("Retrieve evidence", t0, tools, f"{len(hits)} records selected")}


def timeline_agent(state: State) -> dict:
    t0 = time.perf_counter()
    inc = INCIDENTS[state["incident"]]
    events = sorted(({"time": d["when"], "id": d["id"], "title": d["title"], "text": d["text"]}
                     for d in _docs(state) if d["case"] == inc["id"] and d["when"]), key=lambda e: e["time"])
    return {"timeline": events, "trace": _span("Timeline agent", t0, [_tool("order_by_time", inc["id"], len(events))], f"{len(events)} timed records")}


def controls_agent(state: State) -> dict:
    t0 = time.perf_counter()
    inc = state["incident"]
    req = graphstore.required_controls(inc) if state["mode"] == "hybrid+graph" else []
    seen: dict[str, dict] = {}
    for d in _docs(state):
        if d["case"] != inc:
            continue
        for control, result in d["obs"]:
            f = seen.setdefault(control, {"control": control, "failed": [], "held": [], "procedure": ""})
            f[result].append(d["id"])
    for control, procedure in req:
        seen.setdefault(control, {"control": control, "failed": [], "held": [], "procedure": ""})["procedure"] = procedure
    findings = sorted(seen.values(), key=lambda f: f["control"])
    tools = [_tool("graph_query", "controls required for the asset", len(req))]
    return {"findings": findings, "trace": _span("Controls agent", t0, tools, f"{sum(bool(f['failed']) for f in findings)} controls with a failure in evidence")}


def history_agent(state: State) -> dict:
    t0 = time.perf_counter()
    past = [{"id": d["id"], "title": d["title"], "control": c, "fix_level": data.PRIOR_FIX_LEVEL.get(d["id"], ("", ""))[1]}
            for d in _docs(state) if d["kind"] == "past incident" for c, r in d["obs"] if r == "failed"]
    return {"history": past, "trace": _span("History agent", t0, [_tool("find_repeats", state["incident"], len(past))], f"{len(past)} earlier failures of a control")}


def _status(f: dict) -> str:
    kinds = {retrieval.BY_ID[i]["kind"] for i in f["failed"]}
    if f["held"]:
        return "conflicting"
    return "corroborated" if len(kinds) >= 2 else "single source"


def _statement(control: str, cites: list[str]) -> str:
    kinds = sorted({retrieval.BY_ID[i]["kind"] for i in cites})
    return f"Control not met: {data.CONTROLS[control].lower()}. Shown by {', '.join(kinds)}."


def causal(state: State) -> dict:
    t0 = time.perf_counter()
    threads = []
    for f in state["findings"]:
        if not f["failed"]:
            continue
        repeats = [h for h in state["history"] if h["control"] == f["control"]]
        fix, level = data.FIXES[f["control"]]
        weak = [h for h in repeats if h["fix_level"] and data.LEVELS[h["fix_level"]] < data.LEVELS[level]]
        cites = f["failed"] + [h["id"] for h in repeats] + ([f["procedure"]] if f["procedure"] else [])
        threads.append({
            "id": f["control"], "control": data.CONTROLS[f["control"]], "status": _status(f),
            "statement": _statement(f["control"], f["failed"]), "written_by": "rules", "cites": cites,
            "repeat_of": [h["id"] for h in repeats],
            "action": {"text": fix, "level": level,
                       "note": f"The earlier fix was {weak[0]['fix_level']} only and the failure came back" if weak else ""},
            "rejected_draft": None,
        })
    return {"threads": threads, "trace": _span("Causal analysis", t0, [], f"{len(threads)} causal threads")}


SYSTEM = ("You help a workplace safety investigation. Using only the records given, write exactly one sentence of at most "
          "35 words saying what system condition let this control fail. End with the ids of the records you used in square "
          "brackets, for example [E-02]. Add no figures. Never blame a person.")


def _ask(thread: dict, visitor: str) -> dict:
    quoted = "\n".join(f"[{c}] {retrieval.BY_ID[c]['text']}" for c in thread["cites"])
    t0 = time.perf_counter()
    try:
        answer = llm.chat(SYSTEM, f"Control: {thread['control']}\nRecords:\n{quoted}", visitor)
    except RuntimeError as e:
        answer = {"error": str(e)}
    return answer | {"ms": round((time.perf_counter() - t0) * 1000)}


def draft(state: State) -> dict:
    t0 = time.perf_counter()
    if not state["use_model"] or not state["threads"]:
        return {"model_note": "Statements written by rules; no model call.", "trace": _span("Draft statements", t0, [], "rules only")}
    with ThreadPoolExecutor(max_workers=4) as pool:
        answers = list(pool.map(lambda t: _ask(t, state.get("visitor", "")), state["threads"]))
    retrieved = {h["id"] for h in state["hits"]}
    texts = {i: d["text"] for i, d in retrieval.BY_ID.items()}
    threads, calls, kept = [], [], 0
    for t, a in zip(state["threads"], answers, strict=True):
        calls.append(_tool("model_call", f"{t['id']}, {a.get('model') or a.get('error')}, {a['ms']} ms", 0 if "error" in a else 1))
        line = " ".join(a.get("text", "").split())
        if line:
            cites = [c.strip() for group in re.findall(r"\[([^\]]+)\]", line) for c in re.split(r"[,;]", group)]
            problems = gate.check(line, cites, retrieved & set(t["cites"]), texts)
            if problems:
                t = t | {"rejected_draft": {"text": line, "why": "; ".join(problems)}}
            else:
                t, kept = t | {"statement": line, "written_by": "model"}, kept + 1
        threads.append(t)
    errors = sorted({a["error"] for a in answers if "error" in a})
    models = sorted({a["model"] for a in answers if a.get("model")})
    note = (f"Model {', '.join(models)}: {kept} of {len(threads)} drafts passed the checks; rules wrote the rest." if models
            else f"Model not used: {', '.join(errors)}. Statements written by rules.")
    return {"threads": threads, "model_note": note, "trace": _span("Draft statements", t0, calls, note)}


def quality_gate(state: State) -> dict:
    t0 = time.perf_counter()
    retrieved = {h["id"] for h in state["hits"]}
    texts = {i: d["text"] for i, d in retrieval.BY_ID.items()}
    threads = [t | {"gate": gate.check(t["statement"], t["cites"], retrieved, texts)} for t in state["threads"]]
    weak = sum(t["status"] == "single source" for t in threads)
    return {"threads": threads, "trace": _span("Quality gate", t0, [], f"{sum(not t['gate'] for t in threads)} of {len(threads)} pass, {weak} single source")}


def after_causal(state: State) -> str:
    if state["loops"] < 1 and any(t["status"] == "single source" for t in state["threads"]):
        return "search_again"
    return "draft"


def search_again(state: State) -> dict:
    t0 = time.perf_counter()
    seen = {h["id"] for h in state["hits"]}
    hits, tools = list(state["hits"]), []
    for t in state["threads"]:
        if t["status"] != "single source":
            continue
        found = retrieval.search(state["incident"], t["control"], "hybrid" if state["mode"] == "hybrid+graph" else state["mode"], k=4)
        new = [h for h in found if h["id"] not in seen]
        seen |= {h["id"] for h in new}
        hits += [h | {"via": "second search"} for h in new]
        tools.append(_tool("search_evidence", t["control"], len(new)))
    return {"hits": hits, "loops": state["loops"] + 1, "trace": _span("Search again", t0, tools, f"{len(hits) - len(state['hits'])} more records")}


def human_review(state: State) -> Command:
    decisions: Any = interrupt({"threads": [t["id"] for t in state["threads"]]})
    return Command(goto="report", update={"decisions": decisions})


def report(state: State) -> dict:
    t0 = time.perf_counter()
    inc = INCIDENTS[state["incident"]]
    accepted = [t for t in state["threads"] if state["decisions"].get(t["id"]) == "accept"]
    rest = [t for t in state["threads"] if t not in accepted]
    out = [f"{inc['id']}: {inc['title']}", f"{inc['site']}, {inc['date']}", "", "Accepted causes and corrective actions"]
    for n, t in enumerate(accepted, 1):
        plain = re.sub(r" *\[[^]]*\]", "", t["statement"])
        out += [f"{n}. {plain}  Evidence: {', '.join(t['cites'])}",
                f"   Action ({t['action']['level']}): {t['action']['text']}"]
    if not accepted:
        out.append("none")
    out += ["", "Open questions (not accepted by the investigator)"]
    out += [f"- {t['control']} ({t['status']})" for t in rest] or ["none"]
    return {"report": "\n".join(out), "trace": _span("Report", t0, [], f"{len(accepted)} accepted, {len(rest)} open")}


def build():
    g = StateGraph(State)
    specialists = [timeline_agent, controls_agent, history_agent]
    for fn in [retrieve, *specialists, causal, draft, quality_gate, search_again, report]:
        g.add_node(fn.__name__, fn)
    g.add_node("human_review", human_review, destinations=("report",))
    g.add_edge(START, "retrieve")
    for fn in specialists:
        g.add_edge("retrieve", fn.__name__)
        g.add_edge("search_again", fn.__name__)
    g.add_edge([fn.__name__ for fn in specialists], "causal")
    g.add_conditional_edges("causal", after_causal, ["search_again", "draft"])
    g.add_edge("draft", "quality_gate")
    g.add_edge("quality_gate", "human_review")
    g.add_edge("report", END)
    return g.compile(checkpointer=InMemorySaver())
