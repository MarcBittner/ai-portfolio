"""The path of one fault, as a LangGraph StateGraph. Code decides which systems are asked."""

import asyncio
import json
import os
import re
import time
from datetime import date
from typing import Annotated, TypedDict

from langgraph.errors import NodeError, NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, Send

from faultpart import checks, readers, search, systems
from faultpart.world import MACHINE_TYPES, TODAY, Page, Part, Sentence

TIMEOUT = float(os.environ.get("ASK_TIMEOUT", "1.0"))
TRIES = 2
RECENT_DAYS = 90
FAULTS = {f["n"]: f for f in json.loads((readers.DATA / "faults.json").read_text())}


def merged(old, new):
    return {**old, **new}


def added(old, new):
    return old + new


class State(TypedDict, total=False):
    n: int
    reader: str
    fault: dict
    results: Annotated[dict, merged]
    calls: Annotated[list, added]
    pages: list
    prompt: str
    attempts: Annotated[list, added]
    verdicts: Annotated[list, added]
    stopped: str


class Ask(TypedDict):
    system: str
    args: dict
    silent: bool


def send(node, state, system, args):
    return Send(node, {"system": system, "args": args, "silent": system in state["fault"]["silent"]})


def logged(ask, status, tries, ms, result=None):
    call = {"system": ask["system"], "asked": ask["args"], "status": status, "attempts": tries, "ms": ms}
    return {"results": {ask["system"]: result}, "calls": [call]}


async def ask_system(ask: Ask):
    start = time.perf_counter()
    try:
        result = await systems.call(ask["system"], ask["args"], ask["silent"])
    except Exception:  # isError, a result that breaks its schema: unknown, never "none"
        return logged(ask, "error", 1, round((time.perf_counter() - start) * 1000))
    return logged(ask, "answered", 1, round((time.perf_counter() - start) * 1000), result)


def gave_no_answer(join):
    async def handler(ask: Ask, error: NodeError):
        update = logged(ask, "no answer", TRIES, round(TIMEOUT * TRIES * 1000))
        return Command(update=update, goto=join)

    return handler


# --- plain code ---------------------------------------------------------------------------------

def read_code(state: State):
    return {"fault": FAULTS[state["n"]]}


def to_machine(state: State):
    fault = state["fault"]
    return [send("ask_machine", state, "register", {"serial": fault["serial"]}),
            send("ask_machine", state, "codebook", {"codes": fault["codes"]})]


def know_machine(state: State):
    fault, results = state["fault"], state["results"]
    machine, book = results.get("register"), results.get("codebook")
    if machine is None or book is None:
        return {"stopped": f"The {'machine register' if machine is None else 'fault code book'} "
                           "did not answer."}
    if not machine["found"]:
        return {"stopped": f"No machine {fault['serial']} is in the register: check the number on the plate."}
    unknown = [f"{c['spn']}/{c['fmi']}" for c in book["codes"] if not c["known"]]
    if unknown:
        return {"stopped": f"Code {unknown[0]} is not in the fault code book."}
    return {}


def to_papers(state: State):
    if state.get("stopped"):
        return "finish"
    serial = state["fault"]["serial"]
    controllers = sorted({c["controller"] for c in state["fault"]["codes"]})
    sends = [send("ask_papers", state, system, {"serial": serial, "controller": controller})
             for controller in controllers[:1] for system in ("manual", "bulletins")]
    sends.append(send("ask_papers", state, "history", {"serial": serial}))
    delivered = date.fromisoformat(state["results"]["register"]["delivered"])
    if (TODAY - delivered).days < 3 * 365:
        sends.append(send("ask_papers", state, "warranty", {"serial": serial}))
    return sends


def page_of(d):
    body = tuple(Sentence(s["text"], tuple(s["failures"])) for s in d["body"])
    return Page(**{**d, "body": body, "withdraws": tuple(d["withdraws"])})


def choose_pages(state: State):
    results, codes = state["results"], state["fault"]["codes"]
    if results.get("manual") is None:
        return {"stopped": "The service manual system did not answer, so no part may be named."}
    if results.get("bulletins") is None:
        return {"stopped": "The service bulletin system did not answer, so no part may be named."}
    manual = [page_of(d) for d in results["manual"]["pages"]]
    meaning = {(c["spn"], c["fmi"]): c for c in results["codebook"]["codes"]}
    chosen = [page_of(d) for d in results["bulletins"]["pages"]
              if any(d["spn"] == c["spn"] and any(c["fmi"] in s["failures"] for s in d["body"])
                     for c in codes)]
    for code in codes:
        m = meaning[code["spn"], code["fmi"]]
        query = f"{m['measured']} failure type {code['fmi']} {m['failure']}"
        for page in search.rank(manual, query, 3 if len(codes) == 1 else 2):
            if page not in chosen:
                chosen.append(page)
    return {"pages": chosen}


def numbers_on(pages):
    found = {n for p in pages for s in p.sentences for n in re.findall(r"\b[A-Z]-\d{4}\b", s)}
    return sorted(found)


def to_numbers(state: State):
    if state.get("stopped"):
        return "finish"
    numbers = numbers_on(state["pages"])
    return [send("ask_numbers", state, system, {"numbers": numbers}) for system in ("parts", "replaced")]


RULES = """You choose the part a technician takes to a machine that stands still.
Rules of the dealer:
1. Name a part only when a page says to replace it for the failure type reported. If the page says to measure or check first, name no part.
2. A service bulletin wins over the service manual.
3. Give the current part number. If a number was replaced, give the new one.
4. If the code is stored but not active now, name no part.
5. If the history shows the same part of this kind fitted within the last 90 days, name no part.
6. With two codes, answer for the one that is the cause."""

FORM = ('Reply with one JSON object and nothing else: {"part": "<part number>" or null, "quote": '
        '"<one sentence copied word for word from a page above, or empty>", "page": "<its page id, or empty>"}')


def build_prompt(state):
    fault, results = state["fault"], state["results"]
    machine = results["register"]
    lines = [RULES, f"Today is {TODAY.isoformat()}.",
             f"Machine: {MACHINE_TYPES[machine['machine_type']]} {machine['machine_type']}, serial number "
             f"{fault['serial']}, {machine['hours']} operating hours.", "Codes reported by the machine:"]
    for code, m in zip(fault["codes"], results["codebook"]["codes"], strict=True):
        state_of = "active now" if code["active"] else "stored, not active now"
        lines.append(f"- Code {code['spn']}, failure type {code['fmi']} ({m['failure']}), {m['measured']}, "
                     f"{code['controller']} controller, {state_of}.")
    lines.append("History of this machine:")
    history = results.get("history")
    lines += ([f"- {e['date']}: {e['text']}" for e in history["entries"]] if history
              else ["- unknown: the system did not answer"])
    for page in state["pages"]:
        lines.append(f"PAGE {page.page_id} {page.title}")
        lines += [f"- {s}" for s in page.sentences]
    lines.append("Parts list, for the numbers on these pages:")
    lines += [f"- {p['number']} is the {p['name']}" for p in (results.get("parts") or {}).get("parts", [])]
    lines += [f"- {r['old']} was replaced by {r['new']}"
              for r in (results.get("replaced") or {}).get("replaced", [])]
    lines.append(FORM)
    return "\n".join(lines)


def parse(reply):
    match = re.search(r"\{.*\}", reply, re.S)
    try:
        answer = json.loads(match.group(0))
    except (AttributeError, ValueError):
        return None
    part = answer.get("part")
    if part is not None and not isinstance(part, str):
        return None
    return {"part": part or None, "quote": str(answer.get("quote") or ""),
            "page": str(answer.get("page") or "")}


def make_read(read):
    async def read_node(state: State):
        prompt = state.get("prompt") or build_prompt(state)
        if state["reader"] == "cascade":
            size = "large" if state.get("attempts") else "small"
        else:
            size = state["reader"]
        reply = await read(size, prompt)
        return {"prompt": prompt, "attempts": [{"model": size, "reply": reply, "answer": parse(reply)}]}

    return read_node


async def check(state: State):
    attempt = state["attempts"][-1]
    answer = attempt["answer"]
    if answer is None:
        return {"verdicts": [["form"]]}
    update, parts = {}, {}
    if answer["part"]:
        start = time.perf_counter()
        looked = await systems.call("parts", {"numbers": [answer["part"]]})
        ms = round((time.perf_counter() - start) * 1000)
        update["calls"] = [{"system": "parts", "asked": {"numbers": [answer["part"]]}, "status": "answered",
                            "attempts": 1, "ms": ms}]
        parts = {p["number"]: Part(p["number"], p["name"], tuple(
            (f["machine_type"], f["serial_from"], f["serial_to"]) for f in p["fits"])) for p in looked["parts"]}
    if state["results"].get("replaced") is None:
        return {**update, "verdicts": [["current"]]}
    failed = checks.run(
        answer, serial=state["fault"]["serial"], codes=state["fault"]["codes"], pages=state["pages"],
        parts=parts, replaced={r["old"]: r["new"] for r in state["results"]["replaced"]["replaced"]},
        bulletins=[p for p in state["pages"] if p.title.startswith("Service bulletin")])
    return {**update, "verdicts": [failed]}


def after_check(state: State):
    attempt = state["attempts"][-1]
    if state["verdicts"][-1]:
        return "read" if state["reader"] == "cascade" and len(state["attempts"]) == 1 else "finish"
    part = attempt["answer"]["part"]
    if not part:
        return "finish"
    return [send("ask_shelf", state, system, {"numbers": [part]}) for system in ("stock_branch", "truck")]


def look_further(state: State):
    return {}


def to_further(state: State):
    shelf = state["results"].get("stock_branch")
    if shelf is None or any(row["pieces"] for row in shelf["stock"]):
        return "finish"
    part = state["attempts"][-1]["answer"]["part"]
    return [send("ask_further", state, system, {"numbers": [part]}) for system in ("stock_other", "orders")]


def finish(state: State):
    return {}


ASK_NODES = {"ask_machine": "know_machine", "ask_papers": "choose_pages", "ask_numbers": "read",
             "ask_shelf": "look_further", "ask_further": "finish"}


def compile_graph(read=readers.recorded_reader):
    g = StateGraph(State)
    for node, join in ASK_NODES.items():
        g.add_node(node, ask_system, input_schema=Ask, timeout=TIMEOUT,
                   retry_policy=RetryPolicy(max_attempts=TRIES, initial_interval=0.01, jitter=False,
                                            retry_on=NodeTimeoutError),
                   error_handler=gave_no_answer(join))
        g.add_edge(node, join)
    for name, node in (("read_code", read_code), ("know_machine", know_machine),
                       ("choose_pages", choose_pages), ("read", make_read(read)), ("check", check),
                       ("look_further", look_further), ("finish", finish)):
        g.add_node(name, node)
    g.add_edge(START, "read_code")
    g.add_conditional_edges("read_code", to_machine, ["ask_machine"])
    g.add_conditional_edges("know_machine", to_papers, ["ask_papers", "finish"])
    g.add_conditional_edges("choose_pages", to_numbers, ["ask_numbers", "finish"])
    g.add_edge("read", "check")
    g.add_conditional_edges("check", after_check, ["read", "ask_shelf", "finish"])
    g.add_conditional_edges("look_further", to_further, ["ask_further", "finish"])
    g.add_edge("finish", END)
    return g.compile()


async def arun(n, reader, read=None):
    graph = compile_graph(read or readers.recorded_reader)
    state = await graph.ainvoke({"n": n, "reader": reader, "results": {}, "calls": [], "attempts": [], "verdicts": []})
    from faultpart import report

    return report.result(state)


def run(n, reader, read=None):
    return asyncio.run(arun(n, reader, read))
