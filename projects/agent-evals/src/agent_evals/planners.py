"""Planners: given the question and the history so far, choose the next action.

``rule``  deterministic regex intents; deliberately cannot do every task.
``sim``   offline stand-in for an LLM: follows the gold path but makes seeded
          mistakes whose rate depends on how rich the tool descriptions are. It
          models model unreliability, not intelligence, and is labelled as such.
``llm``   a real model through llm.py, used only when a provider is reachable.
"""

import json
import random
import re
from dataclasses import dataclass, field

from agent_evals import llm
from agent_evals.suite import Task, fill
from agent_evals.tools import ARG_NAMES, TOOL_NAMES, tool_catalog


@dataclass
class Action:
    thought: str
    tool: str
    args: dict


@dataclass
class Final:
    thought: str
    answer: str


@dataclass
class Call:
    thought: str
    tool: str
    args: dict
    observation: str
    ok: bool


class Unavailable(RuntimeError):
    """The real model could not be reached; the caller reruns with ``sim``."""


_DATE = r"(\d{4}-\d{2}-\d{2})"
_BETWEEN = re.compile(rf"between\s+{_DATE}\s+and\s+{_DATE}")
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%\s*of\b")
_CONVERT = re.compile(r"convert\s+(\d+(?:\.\d+)?)\s*([a-z]+)\s+to\s+([a-z]+)")
_ARITH = re.compile(r"[(\d][\d\s.()+\-*/^%]*[+\-*/^][\d\s.()+\-*/^%]*[\d)]")
_TARGET = re.compile(
    r"\b(?:in|to)\s+(feet|ft|meters|metres|miles|kilometers|inches|pounds|kilograms)\b"
    r"|\bhow many\s+(feet|miles|meters)\b")
_FEE = re.compile(r"(\d+)\s+(?:standard\s+)?parcels?\b.*\bshipping\b")
_ENTITY = re.compile(
    r"(tower arden|mount kelso|brindle bridge|quillon labs|halden project)")


@dataclass
class _Step:
    thought: str
    tool: str
    args: dict


def rule_plan(question: str) -> list[_Step]:
    q = question.strip()
    low = q.lower()
    pm, bm, cm = _PERCENT.search(low), _BETWEEN.search(low), _CONVERT.search(low)
    ent, tgt, fee = _ENTITY.search(low), _TARGET.search(low), _FEE.search(low)
    if pm and bm and "plus" not in low:
        return [
            _Step("Count the days between the dates.", "date_diff",
                  {"start": bm.group(1), "end": bm.group(2)}),
            _Step("Take the percentage of that count.", "calculator",
                  {"expression": f"{pm.group(1)}/100*{{0}}"})]
    if pm and ent and "plus" not in low:
        return [
            _Step("Look up the figure.", "search", {"query": f"{ent.group(1)} height"}),
            _Step("Take the percentage of it.", "calculator",
                  {"expression": f"{pm.group(1)}/100*{{0#}}"})]
    if pm and "plus" not in low and "minus" not in low:
        num = re.search(r"\d+(?:\.\d+)?", low[pm.end():])
        if num:
            return [_Step("Compute the percentage.", "calculator",
                          {"expression": f"{pm.group(1)}/100*{num.group(0)}"})]
    if cm and " and then " not in low:
        return [_Step("Convert the units.", "convert",
                      {"value": float(cm.group(1)), "from_unit": cm.group(2),
                       "to_unit": cm.group(3)})]
    if ent and tgt and ent.group(1) in ("tower arden", "mount kelso", "brindle bridge"):
        unit = tgt.group(1) or tgt.group(2)
        src = "km" if ent.group(1) == "brindle bridge" else "m"
        topic = "length" if src == "km" else "height"
        return [
            _Step("Look up the measurement.", "search",
                  {"query": f"{ent.group(1)} {topic}"}),
            _Step(f"Convert it to {unit}.", "convert",
                  {"value": "{0#}", "from_unit": src, "to_unit": unit})]
    if fee:
        return [
            _Step("Look up the fee.", "search", {"query": "standard shipping fee"}),
            _Step("Multiply by the parcel count.", "calculator",
                  {"expression": f"{{0#}}*{fee.group(1)}"})]
    if bm and "times" not in low and "and the" not in low:
        return [_Step("Count the days.", "date_diff",
                      {"start": bm.group(1), "end": bm.group(2)})]
    am = _ARITH.search(q)
    if am and not ent:
        expr = am.group(0).strip()
        return [_Step(f"Evaluate {expr}.", "calculator", {"expression": expr})]
    return [_Step("Look this up in the knowledge base.", "search", {"query": q})]


class RulePlanner:
    name = "rule"

    def __init__(self, task: Task):
        self.steps = rule_plan(task.question)

    def next(self, history: list[Call]) -> Action | Final:
        i = len(history)
        if history and not history[-1].ok:
            return Final("A step failed; stop.", "")
        if i >= len(self.steps):
            return Final("Report the last observation.", history[-1].observation)
        s = self.steps[i]
        args = fill(s.args, [c.observation for c in history])
        return Action(s.thought, s.tool, args)


SIM_ERROR_RATE = {"terse": 0.16, "rich": 0.05}
SIM_WRONG_FINAL = {"terse": 0.06, "rich": 0.02}
_WRONG_TOOL = {"calculator": "convert", "convert": "calculator",
               "date_diff": "calculator", "search": "calculator"}


class SimPlanner:
    name = "sim"

    def __init__(self, task: Task, descriptions: str, rng: random.Random):
        self.task, self.rng = task, rng
        self.p = SIM_ERROR_RATE[descriptions]
        self.p_final = SIM_WRONG_FINAL[descriptions]
        self.gi = 0
        self.queue: list[Action] = []

    def _wrong_call(self, g_tool: str, g_args: dict, kind: str) -> Action:
        if kind == "bad_args":
            args = {k: v for k, v in list(g_args.items())[:-1]} or {"x": 1}
            return Action("Call the tool with a shortened argument list.", g_tool, args)
        tool = _WRONG_TOOL[g_tool]
        args = {k: "" for k in ARG_NAMES[tool]}
        first = next(iter(g_args.values()))
        args[ARG_NAMES[tool][0]] = first
        return Action("Pick the tool that looks closest.", tool, args)

    def next(self, history: list[Call]) -> Action | Final:
        if self.queue:
            return self.queue.pop(0)
        if (history and history[-1].ok and self.gi < len(self.task.gold)
                and self._last_matches_gold(history[-1])):
            self.gi += 1
        if self.gi >= len(self.task.gold):
            roll = self.rng.random()
            answer = self.task.final
            if roll < self.p_final:
                answer = "I could not determine the answer."
            return Final("Report the result.", answer)
        g = self.task.gold[self.gi]
        roll, pick = self.rng.random(), self.rng.random()
        if roll >= self.p:
            return Action(f"Call {g.tool}.", g.tool, dict(g.args))
        if pick < 0.30:
            return self._wrong_call(g.tool, g.args, "wrong_tool")
        if pick < 0.55:
            return self._wrong_call(g.tool, g.args, "bad_args")
        if pick < 0.80 and history:
            prev = history[-1]
            return Action("Repeat the previous call to be safe.", prev.tool,
                          dict(prev.args))
        loop = self._wrong_call(g.tool, g.args, "wrong_tool")
        self.queue = [Action(loop.thought, loop.tool, dict(loop.args)) for _ in range(2)]
        return loop

    def _last_matches_gold(self, call: Call) -> bool:
        g = self.task.gold[self.gi]
        return call.tool == g.tool and call.observation == g.observation


_SYSTEM = (
    "You control a tool-using agent. Reply with ONLY a JSON object, either "
    '{"thought": str, "tool": one of the tool names, "args": {...}} to call a tool, '
    'or {"thought": str, "final": str} when done. Tools:\n')


class LlmPlanner:
    name = "llm"

    def __init__(self, task: Task, descriptions: str, provider: str | None,
                 fallbacks: list[str]):
        self.task, self.provider, self.fallbacks = task, provider, fallbacks
        self.system = _SYSTEM + tool_catalog(descriptions)
        self.model = ""
        self.used_provider = ""

    def prompt(self, history: list[Call]) -> str:
        lines = [f"QUESTION: {self.task.question}"]
        for i, c in enumerate(history):
            lines.append(f"STEP {i}: {c.tool}({json.dumps(c.args)}) -> {c.observation}")
        return "\n".join(lines)

    def next(self, history: list[Call]) -> Action | Final:
        parsed, res = llm.complete_json(self.prompt(history), self.system, self.provider)
        for f in res.fallbacks:
            if f not in self.fallbacks:
                self.fallbacks.append(f)
        if res.provider == "offline":
            raise Unavailable("no provider answered")
        self.model, self.used_provider = res.model, res.provider
        if not isinstance(parsed, dict):
            return Action("(unparseable model output)", "invalid", {})
        thought = str(parsed.get("thought", ""))[:300]
        if "final" in parsed:
            return Final(thought, str(parsed["final"])[:500])
        tool, args = parsed.get("tool"), parsed.get("args")
        if tool not in TOOL_NAMES or not isinstance(args, dict):
            return Action(thought, str(tool)[:40], {})
        return Action(thought, tool, args)


@dataclass
class PlannerInfo:
    name: str
    model: str = ""
    provider: str = ""
    fallbacks: list[str] = field(default_factory=list)
