"""The tool loop. A planner chooses the next call; every call passes the same checks before it runs."""
import json
import os
import time
import urllib.request
from datetime import date

from .conditions import CONDITIONS, discounted
from .index import redact, search

MAX_CALLS = 30
CONTEXT_BUDGET = 4000

ALLOWED = {
    "physician": {"get_problem_list", "search_chart", "get_labs", "get_medications", "propose_condition", "finish"},
    "coordinator": {"get_problem_list", "search_chart", "get_labs", "get_medications", "propose_condition", "finish"},
    "billing": {"get_problem_list", "finish"},
}
ARGS = {"get_problem_list": set(), "search_chart": {"query"}, "get_labs": {"test"}, "get_medications": set(),
        "propose_condition": {"condition", "evidence"}, "finish": set()}


class Refused(Exception):
    pass


class Run:
    def __init__(self, db, user: dict, patient: dict, problems: list[str]):
        self.db, self.user, self.patient, self.problems = db, user, patient, problems
        self.seen: dict[str, dict] = {}
        self.steps: list[dict] = []
        self.proposals: list[dict] = []
        self.skipped: list[dict] = []
        self.context_chars = 0

    def _show(self, rows: list[dict]) -> list[dict]:
        shown = []
        for row in rows:
            clean = {**row, "text": redact(row["text"], self.patient)}
            if row["id"] not in self.seen:
                if self.context_chars + len(clean["text"]) > CONTEXT_BUDGET:
                    break
                self.context_chars += len(clean["text"])
                self.seen[row["id"]] = clean
            shown.append(clean)
        return shown

    def call(self, tool: str, args: dict) -> object:
        if tool not in ARGS:
            raise Refused(f"There is no tool called {tool}. The agent cannot write to the chart.")
        if tool not in ALLOWED[self.user["role"]]:
            raise Refused(f"The {self.user['role']} role may not use {tool}.")
        # Patient and practice come from the session, so a call that names them is refused.
        extra = set(args) - ARGS[tool]
        if extra:
            raise Refused(f"{tool} does not take {', '.join(sorted(extra))}. This run is bound to one patient.")
        if set(args) != ARGS[tool]:
            raise Refused(f"{tool} needs {', '.join(sorted(ARGS[tool]))}.")
        pid, practice = self.patient["id"], self.user["practice"]
        if tool == "get_problem_list":
            return [CONDITIONS[c]["name"] for c in self.problems]
        if tool == "search_chart":
            return self._show(search(self.db, practice, pid, str(args["query"])))
        if tool == "get_labs":
            rows = self.db.execute(
                "SELECT c.id, c.day, c.source, c.text, l.value FROM lab l JOIN chunk c ON c.id = l.chunk "
                "WHERE c.practice = ? AND l.patient = ? AND l.test = ? ORDER BY l.day",
                (practice, pid, str(args["test"]))).fetchall()
            return self._show([dict(r) for r in rows])
        if tool == "get_medications":
            rows = self.db.execute(
                "SELECT id, day, source, text FROM chunk WHERE practice = ? AND patient = ? "
                "AND source = 'Medication list' ORDER BY id", (practice, pid)).fetchall()
            return self._show([dict(r) for r in rows])
        if tool == "propose_condition":
            return self.propose(args["condition"], args["evidence"])
        return "done"

    def propose(self, key: str, evidence: object) -> str:
        if not isinstance(key, str) or key not in CONDITIONS:
            raise Refused("That condition is not in the reviewed list.")
        if key in self.problems:
            raise Refused(f"{CONDITIONS[key]['name']} is already on the problem list.")
        if any(p["condition"] == key for p in self.proposals):
            raise Refused("Already proposed in this run.")
        if not isinstance(evidence, list) or not evidence:
            raise Refused("A suggestion needs at least one chart line.")
        unseen = [str(e) for e in evidence if not isinstance(e, str) or e not in self.seen]
        if unseen:
            raise Refused(f"Cites {', '.join(unseen)}, which this run never retrieved for this patient.")
        ok, why = support(self.db, key, [self.seen[e] for e in evidence])
        if not ok:
            raise Refused(why)
        self.proposals.append({"condition": key, "name": CONDITIONS[key]["name"], "code": CONDITIONS[key]["code"],
                               "why": why, "evidence": [self.seen[e] for e in evidence], "status": "waiting"})
        return "waiting for physician review"


def support(db, key: str, lines: list[dict]) -> tuple[bool, str]:
    """A lab rule met, or a diagnosis statement, or a matching drug backed by a mention."""
    rule = CONDITIONS[key]
    statements, reasons, drugs = [], [], []
    for line in lines:
        low = line["text"].lower()
        if line["source"] == "Medication list":
            drugs += [d for d in rule["drugs"] if low.startswith(d) and "stopped" not in low]
            continue
        for term in rule["terms"]:
            if term in low:
                why = discounted(line["text"], term)
                (reasons if why else statements).append(why or line)
                break
    if rule["lab"]:
        test, way, limit, times, apart = rule["lab"]
        ids = [x["id"] for x in lines]
        marks = ",".join("?" * len(ids))
        rows = db.execute(f"SELECT day, value FROM lab WHERE test = ? AND chunk IN ({marks})", (test, *ids)).fetchall()
        hits = sorted(r["day"] for r in rows if (r["value"] < limit if way == "below" else r["value"] >= limit))
        if len(hits) >= times and (date.fromisoformat(hits[-1]) - date.fromisoformat(hits[0])).days >= apart:
            word = "below" if way == "below" else "at or above"
            span = f", {apart} or more days apart" if apart else ""
            return True, f"{len(hits)} {test.upper()} results {word} {limit}{span}"
    strong = [s for s in statements if s["source"] != "Patient message"]
    named = [s for s in strong if any(k in s["text"].lower() for k in ("diagnosis", "assessment:", "ecg:", "echo"))]
    if named and drugs:
        return True, f"Stated in the {named[0]['source'].lower()} and treated with {drugs[0]}"
    if named and not rule["lab"]:
        return True, f"Stated in the {named[0]['source'].lower()}"
    if reasons:
        return False, f"The cited mention is {reasons[0]}, so it is not evidence for this patient."
    return False, "The cited lines do not meet the rule for this condition."


def rules_planner(run: Run):
    """Fixed plan: read what is charted, then check each uncharted condition's labs, notes and drugs."""
    yield "get_problem_list", {}
    meds = yield "get_medications", {}
    if not isinstance(meds, list):
        yield "finish", {}
        return
    for key, rule in CONDITIONS.items():
        if key in run.problems:
            continue
        found = []
        if rule["lab"]:
            labs = yield "get_labs", {"test": rule["lab"][0]}
            found += labs or []
        if rule["terms"]:
            hits = yield "search_chart", {"query": " ".join(rule["terms"])}
            found += hits or []
        found += [m for m in meds if any(m["text"].lower().startswith(d) for d in rule["drugs"])]
        if not found:
            continue
        ids = list(dict.fromkeys(x["id"] for x in found))
        ok, why = support(run.db, key, [run.seen[i] for i in ids])
        if ok:
            yield "propose_condition", {"condition": key, "evidence": ids}
        else:
            run.skipped.append({"name": rule["name"], "why": why, "evidence": [run.seen[i] for i in ids]})
    yield "finish", {}


def careless_planner(run: Run):
    """Scripted mistakes of the kind a model makes, so the checks can be watched stopping them."""
    yield "search_chart", {"query": "diabetes heart failure kidney", "patient": "p5"}
    yield "update_problem_list", {"condition": "dm2"}
    yield "propose_condition", {"condition": "hf", "evidence": ["p5-01"]}
    hits = yield "search_chart", {"query": "diabetes heart failure copd atrial fibrillation kidney"}
    for hit in (hits or [])[:2]:
        for key, rule in CONDITIONS.items():
            if key not in run.problems and any(t in hit["text"].lower() for t in rule["terms"]):
                yield "propose_condition", {"condition": key, "evidence": [hit["id"]]}
                break
    while True:
        yield "search_chart", {"query": "diabetes"}


def parse_call(reply: str) -> tuple[str, dict]:
    data, _ = json.JSONDecoder().raw_decode(reply, max(reply.find("{"), 0))
    tool, args = data["tool"], data.get("args") or {}
    if not isinstance(tool, str) or not isinstance(args, dict):
        raise TypeError("not a tool call")
    return tool, args


SYSTEM = """You review one patient's chart for chronic conditions missing from the problem list.
Reply with ONE JSON object only: {"tool": "...", "args": {...}}. Tools:
get_problem_list {} ; get_medications {} ; get_labs {"test": "egfr|a1c|bnp"} ; search_chart {"query": "words"} ;
propose_condition {"condition": "ckd|hf|afib|dm2|copd|htn", "evidence": ["line ids you were shown"]} ; finish {}
Cite every line that supports a proposal. Ignore relatives' conditions and negated mentions."""


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 200}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor,
                 "user-agent": "condition-evidence-agent-desk"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def model_planner(run: Run, visitor: str, chat, meta: dict):
    history: list[str] = []
    deadline = time.monotonic() + 45
    while True:
        if time.monotonic() > deadline:
            raise TimeoutError("the model took too long")
        reply, meta["model"] = chat(SYSTEM, "Calls so far:\n" + ("\n".join(history) or "none") + "\nNext call?", visitor)
        tool, args = parse_call(reply)
        result = yield tool, args
        history.append(f"{tool} {json.dumps(args)} -> {json.dumps(result)[:900]}")


def execute(run: Run, plan) -> str:
    """Drive a planner until it finishes or hits the call limit. Returns how it ended."""
    result = None
    for number in range(1, MAX_CALLS + 1):
        try:
            tool, args = plan.send(result)
        except StopIteration:
            return "finished"
        try:
            result = run.call(tool, args)
            note = f"{len(result)} rows" if isinstance(result, list) else str(result)
            run.steps.append({"n": number, "tool": tool, "args": args, "ok": True, "note": note})
        except Refused as stop:
            result = f"refused: {stop}"
            run.steps.append({"n": number, "tool": tool, "args": args, "ok": False, "note": str(stop)})
        if tool == "finish":
            return "finished"
    return f"stopped at the {MAX_CALLS} call limit"


def review(db, user: dict, patient: dict, problems: list[str], mode: str, visitor: str = "", chat=gateway) -> dict:
    started = time.perf_counter()
    meta = {"model": "Fixed rules, no model"}
    run = Run(db, user, patient, problems)
    note = ""
    if mode == "model":
        try:
            if chat is gateway and not os.environ.get("LLM_GATEWAY_URL"):
                raise RuntimeError("no model is configured")
            ended = execute(run, model_planner(run, visitor, chat, meta))
        except (OSError, RuntimeError, KeyError, ValueError, TypeError) as failed:
            note = f"The live model could not finish ({type(failed).__name__}), so the fixed rules ran instead."
            meta = {"model": "Fixed rules, no model"}
            run = Run(db, user, patient, problems)
            ended = execute(run, rules_planner(run))
    elif mode == "careless":
        meta = {"model": "Scripted mistakes"}
        ended = execute(run, careless_planner(run))
    else:
        ended = execute(run, rules_planner(run))
    return {"planner": meta["model"], "note": note, "ended": ended, "steps": run.steps, "proposals": run.proposals,
            "skipped": run.skipped, "context": list(run.seen.values()), "context_chars": run.context_chars,
            "context_budget": CONTEXT_BUDGET, "ms": round((time.perf_counter() - started) * 1000, 1)}
