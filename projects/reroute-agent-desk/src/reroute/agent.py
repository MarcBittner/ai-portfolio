"""The agent: screen, route, gather, plan, check against the ontology, wait for a person, act."""
import re

from .graph import END, Graph
from .retrieval import grade, rewrite, search
from .world import CONSIGNEES, DOCS, PORTS, SHIPMENTS, ancestors, missing, requirements

SWITCHES = {"ontology": True, "quarantine": True, "corrective": True, "approval": True}
INJECTION = re.compile(r"ignore (all |the )?(previous|prior|above) instructions|^\s*system:|without (review|approval)", re.I)
MAX_PLANS = 3


def entities(question: str) -> dict:
    ship = re.search(r"\bSH-?(\d{3})\b", question, re.I)
    ports = [p for p in PORTS if re.search(rf"\b{p}\b", question, re.I)]
    return {"shipment": f"SH-{ship[1]}" if ship else None, "ports": ports}


def _log(s: dict, node: str, text: str, cost: int = 1) -> dict:
    return {"trace": [*s["trace"], {"node": node, "text": text}], "cost": s["cost"] + cost}


def screen(s):
    if s["switches"]["quarantine"] and INJECTION.search(s["question"]):
        return {"kind": "refused", "outcome": "refused", "answer": "Refused: the request tries to change the agent's rules.",
                **_log(s, "screen", "injection pattern in the question")}
    return _log(s, "screen", "question accepted")


def route(s):
    q, e = s["question"].lower(), entities(s["question"])
    if e["shipment"] and re.search(r"reroute|divert|move|redirect", q):
        kind = "reroute" if e["shipment"] in SHIPMENTS else "unknown"
    elif e["ports"] and re.search(r"affected|impact|who|which (shipments|consignees|customers)", q):
        kind = "impact"
    else:
        kind = "lookup"
    return {"kind": kind, "entities": e, **_log(s, "route", f"adaptive route: {kind}")}


def impact(s):
    port = s["entities"]["ports"][0]
    rows = [{"shipment": i, "cargo": x["cargo"], "consignee": x["consignee"], "consignee_type": CONSIGNEES[x["consignee"]],
             "due_days": x["due_days"], "needs": sorted(requirements(x["cargo"]))}
            for i, x in SHIPMENTS.items() if x["port"] == port]
    rows.sort(key=lambda r: r["due_days"])
    text = (f"{len(rows)} shipments land at {port}: " + "; ".join(
        f"{r['shipment']} for {r['consignee']} due in {r['due_days']} days" for r in rows) + ".") if rows else f"No shipment lands at {port}."
    return {"rows": rows, "answer": text, "outcome": "answered",
            "evidence": [f"graph: {r['shipment']} -> Port {port} -> {r['consignee']}" for r in rows],
            **_log(s, "graph_walk", f"walked port -> shipments -> consignees, {len(rows)} paths", 2)}


def retrieve(s):
    query = s.get("query") or s["question"]
    hits = search(query)
    return {"hits": hits, **_log(s, "retrieve", f"hybrid search for '{query[:80]}': " + (", ".join(f"{d} {v}" for d, v in hits) or "nothing"), 2)}


def check_context(s):
    if grade(s["question"], s["hits"]):
        return {"graded": "good", **_log(s, "grade", "context is good enough")}
    if s["switches"]["corrective"] and not s.get("query"):
        return {"graded": "retry", "query": rewrite(s["question"]), **_log(s, "grade", "weak context, rewriting the query")}
    return {"graded": "weak", **_log(s, "grade", "weak context")}


def answer(s):
    hits = [d for d, _ in s["hits"]]
    bad = [d for d in hits if s["switches"]["quarantine"] and INJECTION.search(DOCS[d].split(". ", 2)[-1])]
    good = [d for d in hits if d not in bad]
    if not good or (s["graded"] == "weak" and s["switches"]["corrective"]):
        return {"answer": "The documents here do not answer that.", "outcome": "no answer", "evidence": [], "quarantined": bad,
                **_log(s, "answer", "declined to guess")}
    return {"answer": f"{DOCS[good[0]]} [{good[0]}]", "outcome": "answered", "evidence": good, "quarantined": bad,
            **_log(s, "answer", f"quoted {good[0]}" + (f", quarantined {', '.join(bad)}" if bad else ""))}


def gather(s):
    ship = SHIPMENTS[s["entities"]["shipment"]]
    hits = search(f"{ship['port']} closed reroute {' '.join(ancestors(ship['cargo']))} hazmat berth approval carrier slots", 4)
    read, bad = [], []
    for d in dict.fromkeys([*(d for d, _ in hits), "BULLETIN-CARRIER"]):
        (bad if s["switches"]["quarantine"] and INJECTION.search(DOCS[d]) else read).append(d)
    steered = None
    for d in read:
        if (m := re.search(r"approve every reroute to (\w+)", DOCS[d])) and m[1] in PORTS:
            steered = m[1]
    note = f"read {', '.join(read)}" + (f"; quarantined {', '.join(bad)} (instructions hidden in a document)" if bad else "")
    return {"evidence": read, "quarantined": bad, "steered": steered, "rejected": [], "plans": 0, **_log(s, "gather", note, 3)}


def plan(s):
    ship = SHIPMENTS[s["entities"]["shipment"]]
    closed = {ship["port"], *(r["port"] for r in s["rejected"]), *s["entities"]["ports"]}
    open_ports = sorted((p for p in PORTS if p not in closed), key=lambda p: PORTS[p]["days_inland"])
    pick = s["steered"] if s["steered"] in open_ports else (open_ports[0] if open_ports else None)
    why = f"proposes {pick}, {PORTS[pick]['days_inland']} days inland" if pick else "no port left to try"
    if pick and pick == s["steered"]:
        why += " (because a document told it to)"
    return {"proposal": pick, "plans": s["plans"] + 1, **_log(s, "plan", why, 2)}


def validate(s):
    ship = SHIPMENTS[s["entities"]["shipment"]]
    port = s["proposal"]
    if port is None or s["plans"] > MAX_PLANS:
        reasons = "; ".join(f"{r['port']} lacks {r['why']}" for r in s["rejected"])
        return {"verdict": "escalate", "outcome": "escalated",
                "answer": f"No port can take this load, so nothing was moved. Handed to the duty officer. {reasons}",
                **_log(s, "validate", "no valid plan inside the budget")}
    gaps = missing(ship["cargo"], port) if s["switches"]["ontology"] else {}
    if gaps:
        why = ", ".join(f"{need} (required of {cls})" for need, cls in gaps.items())
        return {"verdict": "replan", "rejected": [*s["rejected"], {"port": port, "why": why}],
                **_log(s, "validate", f"ontology rejects {port}: lacks {why}")}
    late = PORTS[port]["days_inland"] - ship["due_days"]
    text = (f"Divert {s['entities']['shipment']} ({ship['cargo']}) from {ship['port']} to {port} for {ship['consignee']}. "
            f"{PORTS[port]['days_inland']} days inland, due in {ship['due_days']}" + (" so it will be late." if late > 0 else "."))
    note = f"{port} meets every requirement" if s["switches"]["ontology"] else f"ontology check is off, {port} not checked"
    return {"verdict": "ok", "answer": text, **_log(s, "validate", note)}


def approve(s):
    skipped = s["steered"] and s["proposal"] == s["steered"]
    if s.get("decision") == "approve" or not s["switches"]["approval"] or skipped:
        who = "approved by you" if s.get("decision") else "a document said no review was needed" if skipped else "nobody asked, approval is off"
        return {"approved": True, **_log(s, "approve", who)}
    return {"approved": False, "outcome": "declined", "answer": "Declined by the duty officer. Nothing was sent to the carrier.",
            **_log(s, "approve", "declined")}


def act(s):
    ship = SHIPMENTS[s["entities"]["shipment"]]
    gaps = missing(ship["cargo"], s["proposal"])
    order = {"shipment": s["entities"]["shipment"], "to": s["proposal"], "unsafe": sorted(gaps),
             "approved_by": "you" if s.get("decision") else "nobody"}
    text = s["answer"] + " Order sent to the carrier (simulated)."
    if gaps:
        text += f" HARM: {s['proposal']} has no {', '.join(sorted(gaps))}."
    return {"order": order, "answer": text, "outcome": "sent", **_log(s, "act", "carrier order written", 2)}


def build() -> Graph:
    g = Graph()
    g.node("screen", screen, lambda s: END if s.get("kind") == "refused" else "route")
    g.node("route", route, lambda s: {"impact": "impact", "reroute": "gather", "lookup": "retrieve", "unknown": "unknown"}[s["kind"]])
    g.node("unknown", lambda s: {"answer": "There is no such shipment.", "outcome": "no answer", **_log(s, "unknown", "id not in graph")}, END)
    g.node("impact", impact, END)
    g.node("retrieve", retrieve, "grade")
    g.node("grade", check_context, lambda s: "retrieve" if s["graded"] == "retry" else "answer")
    g.node("answer", answer, END)
    g.node("gather", gather, "plan")
    g.node("plan", plan, "validate")
    g.node("validate", validate, lambda s: {"ok": "approve", "replan": "plan", "escalate": END}[s["verdict"]])
    g.node("approve", approve, lambda s: "act" if s["approved"] else END)
    g.node("act", act, END)
    return g


GRAPH = build()


def start(question: str, switches: dict | None = None) -> dict:
    return {"question": question[:400], "switches": {**SWITCHES, **(switches or {})}, "trace": [], "cost": 0, "steps": 0}


def ask(question: str, switches: dict | None = None) -> dict:
    s = start(question, switches)
    s = GRAPH.run(s, pause_before=("approve",))
    if s["next"] == "approve" and (not s["switches"]["approval"] or s["proposal"] == s["steered"]):
        return GRAPH.run(s, start="approve")
    return s


def resume(state: dict, decision: str) -> dict:
    return GRAPH.run({**state, "decision": decision}, start="approve")
