"""Agent runtime: budget, route, plan, call tools over MCP, answer, check the answer."""
from __future__ import annotations

import re
import time

from . import llm, tools
from .policy import LANES, Policy, classify, cost, highest, redact, route, within_budget

PLAN_SYSTEM = "You pick tools for an agent. Reply with every tool name that helps, comma separated, nothing else."
ANSWER_SYSTEM = ("You are an assistant inside a care-software company. Using only the tool results, say the cause and the next action "
                 "in at most two short sentences. Do not invent numbers.")


# Shared skills: evidence a task always needs, whatever the model remembered to ask for.
SKILLS = {"get_ci_run": "get_diff"}


def rule_plan(request: str) -> list[str]:
    q = request.lower()
    if re.search(r"medications?|diagnos|contact", q):
        return ["get_resident"]
    if "reminder" in q and "r-" in q:
        return ["get_reminder_history"]
    if re.search(r"\bci\b|build|fail|pull request|\bpr\b", q):
        return ["get_ci_run", "get_diff"]
    return ["get_usage_stats"]


def parse_plan(text: str) -> list[str]:
    return sorted((n for n in tools.TOOLS if n in text), key=text.index)[:3]


def grounded(answer: str, evidence: str) -> list[str]:
    """Numbers the answer states that the evidence does not contain."""
    seen = set(re.findall(r"\d+(?:\.\d+)?", evidence))
    return [n for n in re.findall(r"\d+(?:\.\d+)?", answer) if n not in seen]


def rule_answer(results: list[tuple[str, str]]) -> str:
    text = " ".join(r for _, r in results)
    if "Display only" in text:
        return ("The unit tablet lost its connection and the reminder channel fell back to Display only before the due time. "
                "Reconnect the tablet and re-send the reminder.")
    if "to 600 (new value)" in text:
        return "The change raised the reminder grace period from 60 to 600 seconds, so the reminder misses the 120 second test window. Restore the 60 second value."
    return redact(text)[:300] or "No record."


def _ask(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[llm.Reply | None, int, str]:
    started = time.perf_counter()
    try:
        reply, problem = llm.chat(system, prompt, visitor, max_tokens), ""
    except llm.LimitReached:
        reply, problem = None, "offline rules (free model allowance used up)"
    except llm.Busy:
        reply, problem = None, "offline rules (free model busy, try again shortly)"
    return reply, int((time.perf_counter() - started) * 1000), problem


def run(agent: str, request: str, state: dict, use_model: bool, visitor: str, policy: Policy | None = None) -> dict:
    policy = policy or Policy()
    who = tools.AGENTS[agent]
    task, down = who["task"], frozenset(state["down"])
    spans: list[dict] = []
    out = {"agent": agent, "team": who["team"], "spans": spans, "answer": "", "source": "the platform itself, not a model", "cost_usd": 0.0}

    def span(kind: str, status: str, detail: str, **extra) -> None:
        spans.append({"step": kind, "status": status, "detail": detail, **extra})

    def finish(outcome: str) -> dict:
        out["outcome"] = outcome
        state["spent"][agent] = state["spent"].get(agent, who["spent"]) + out["cost_usd"]
        state["traces"].append({"n": len(state["traces"]) + 1, "agent": agent, "outcome": outcome, "cost_usd": round(out["cost_usd"], 6),
                                "request": redact(request)[:120]})
        del state["traces"][:-30]
        return out

    spent = state["spent"].get(agent, who["spent"])
    span("identity", "ok", f"{agent}, team {who['team']}, may call: {', '.join(who['tools'])}")
    if not within_budget(spent, who["budget"]):
        span("budget", "blocked", f"${spent:.2f} of ${who['budget']:.2f} spent this month. Refused before any model call.")
        out["answer"] = "Your team's monthly AI budget is used up. The budget owner can raise it."
        return finish("blocked: budget")
    span("budget", "ok", f"${spent:.2f} of ${who['budget']:.2f} spent this month")

    def pick_lane(data_class: str, label: str) -> str | None:
        r = route(policy, task, data_class, down)
        span(label, "ok" if r.lane else "blocked",
             f"{r.lane or 'no lane'}: {r.why}", skipped=[f"{n}: {w}" for n, w in r.skipped], data_class=data_class)
        return r.lane

    request_class = classify(request)
    lane = pick_lane(request_class, "route (planning)")
    if lane is None:
        out["answer"] = "No approved model can take this right now. The request was not sent anywhere else."
        return finish("blocked: no lane")

    safe_request = redact(request)
    catalog = "\n".join(f"{n}: {d[0]}" for n, d in tools.TOOLS.items())
    prompt = f"Tools:\n{catalog}\n\nRequest: {safe_request}"
    reply, ms, problem = _ask(PLAN_SYSTEM, prompt, visitor, 40) if use_model else (None, 0, "")
    picked = parse_plan(reply.text) if reply else []
    planner = llm.source_label(reply) if picked else llm.source_label(reply, used_fallback=bool(reply))
    planner = problem or planner
    picked = picked or rule_plan(request)
    plan_cost = cost(lane, PLAN_SYSTEM, prompt, ", ".join(picked))
    out["cost_usd"] += plan_cost
    added = [extra for name, extra in SKILLS.items() if name in picked and extra not in picked]
    picked += added
    span("plan", "ok", f"asked for: {', '.join(picked)}" + (f" ({', '.join(added)} added by the shared CI triage skill)" if added else ""),
         model=planner, model_ms=ms, cost_usd=plan_cost, sent=prompt)

    results: list[tuple[str, str]] = []
    for i, name in enumerate(picked):
        message = {"jsonrpc": "2.0", "id": i + 1, "method": "tools/call",
                   "params": {"name": name, "arguments": tools.args_from(name, request)}}
        response = tools.mcp(agent, message)
        if "error" in response:
            span("MCP tools/call", "blocked", f"{name}: {response['error']['message']}", rpc=response)
        else:
            text = response["result"]["content"][0]["text"]
            results.append((name, text))
            span("MCP tools/call", "ok", f"{name}: {redact(text)}", data_class=classify(text))
    if not results:
        out["answer"] = "Refused: this agent is not allowed to read what the request needs."
        return finish("blocked: tool grant")

    evidence = "\n".join(f"[{n}] {t}" for n, t in results)
    data_class = highest(request_class, classify(evidence))
    lane = pick_lane(data_class, "route (answer)")
    if lane is None:
        out["answer"] = "The tools returned data that no available model may see. Nothing was sent; a person should take this."
        return finish("blocked: no lane")

    prompt = f"Request: {safe_request}\nTool results:\n{redact(evidence)}"
    reply, ms, problem = _ask(ANSWER_SYSTEM, prompt, visitor, 90) if use_model else (None, 0, "")
    invented = grounded(reply.text, prompt) if reply else []
    if reply and not invented:
        out["answer"], out["source"] = reply.text, llm.source_label(reply)
    else:
        out["answer"] = rule_answer(results)
        out["source"] = problem or llm.source_label(reply, used_fallback=bool(reply))
    answer_cost = cost(lane, ANSWER_SYSTEM, prompt, out["answer"])
    out["cost_usd"] += answer_cost
    span("answer", "ok", out["source"], model=out["source"], model_ms=ms, cost_usd=answer_cost, sent=prompt,
         lane_ms=LANES[lane].latency_ms)
    if invented:
        span("grounding check", "blocked", f"model stated numbers not in the evidence ({', '.join(invented[:3])}); its answer was discarded")
    else:
        span("grounding check", "ok", "every number in the answer appears in what the model was given")
    return finish("resolved")
