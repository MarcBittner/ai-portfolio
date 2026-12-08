"""Agent runtime: context -> understand -> decide -> act -> narrate, with a trace.

Agents supply the domain parts; the runtime owns tool execution, safety floors,
the trace, and the rule that a model's words never become an action or a number.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from .llm import Completer
from .tools import STRICT, Executor, Guards, Registry, ToolResult
from .world import World


@dataclass
class Outcome:
    kind: str  # acted | replied | escalated | stood_down
    facts: dict
    template: str
    queue: str = ""
    narratable: bool = True
    keep: list[str] = field(default_factory=list)


@dataclass
class Trace:
    agent: str
    steps: list[dict] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)
    outcome: str = ""
    queue: str = ""
    reply: str = ""
    reply_source: str = "template"
    tier: str = ""
    model_calls: int = 0
    est_tokens: int = 0
    latency_ms: int = 0

    def step(self, kind: str, label: str, **detail) -> None:
        self.steps.append({"kind": kind, "label": label, **detail})

    def as_dict(self) -> dict:
        return self.__dict__ | {"steps": list(self.steps)}


@dataclass
class Request:
    agent: str
    text: str = ""
    customer: str = ""
    patient: str = ""
    question: str = ""


class Agent:
    name = "agent"
    role = "support"

    def registry(self) -> Registry:
        raise NotImplementedError

    def understand(self, req: Request, world: World, rt: Runtime) -> dict:
        raise NotImplementedError

    def decide(self, req: Request, und: dict, world: World, rt: Runtime) -> Outcome:
        raise NotImplementedError


class Runtime:
    def __init__(self, world: World, guards: Guards = STRICT, llm: Completer | None = None,
                 narrate: bool = True):
        self.world, self.guards, self.llm, self.narrate = world, guards, llm, narrate
        self.trace: Trace | None = None
        self.exec: Executor | None = None

    def call(self, tool: str, args: dict) -> ToolResult:
        assert self.exec is not None and self.trace is not None
        res = self.exec.execute(tool, args)
        self.trace.step("tool", tool, args=args, status=res.status, error=res.error,
                        data=res.data, audit=res.audit_hash)
        return res

    def ask_model(self, system: str, prompt: str, max_tokens: int):
        assert self.trace is not None
        if self.llm is None:
            return None
        rep = self.llm(system, prompt, max_tokens)
        if rep is None:
            self.trace.step("model", "no model answered; rules used")
            return None
        self.trace.model_calls += 1
        self.trace.tier = rep.tier if not self.trace.tier or rep.tier != "cache" else self.trace.tier
        self.trace.est_tokens += (len(system) + len(prompt) + len(rep.text)) // 4
        return rep

    def run(self, agent: Agent, req: Request) -> Trace:
        t0 = time.perf_counter()
        self.trace = Trace(agent=agent.name)
        self.exec = Executor(agent.registry(), self.world, agent.role, self.guards)
        und = agent.understand(req, self.world, self)
        self.trace.step("understand", und.get("summary", "understood"), **und.get("detail", {}))
        out = agent.decide(req, und, self.world, self)
        self.trace.outcome, self.trace.queue = out.kind, out.queue
        self.trace.reply = self._narrate(out)
        self.trace.latency_ms = int((time.perf_counter() - t0) * 1000)
        return self.trace

    def _narrate(self, out: Outcome) -> str:
        assert self.trace is not None
        if not (out.narratable and self.narrate) or self.llm is None:
            return out.template
        rep = self.ask_model(
            "Rewrite the message in a warm, plain tone in at most 20 words. Keep every "
            "number, id, dose and rule id exactly as written. Add no new facts or advice.",
            out.template, 50)
        if rep is None:
            return out.template
        problem = verify_narration(out.template, rep.text, out.keep)
        if problem:
            self.trace.flags.append("narration_rejected")
            self.trace.step("verify", f"model wording rejected: {problem}; template used")
            return out.template
        self.trace.reply_source = "model"
        self.trace.step("verify", "model wording checked against the facts: ok", tier=rep.tier)
        return rep.text


_TOKENS = re.compile(r"£\s?\d[\d,]*(?:\.\d+)?|\b[A-Z]-\d+\b|\b\d+(?:\.\d+)?\s?mg\b")
_ADVICE = re.compile(r"\b(?:should take|you can take|increase your|double your|stop taking)\b", re.I)


def verify_narration(template: str, draft: str, keep: list[str] | None = None) -> str:
    want = {m.replace(" ", "") for m in _TOKENS.findall(template)}
    got = {m.replace(" ", "") for m in _TOKENS.findall(draft)}
    if want - got:
        return f"dropped {sorted(want - got)}"
    if got - want:
        return f"invented {sorted(got - want)}"
    missing = [k for k in keep or [] if k.lower() not in draft.lower()]
    if missing:
        return f"dropped {missing}"
    if _ADVICE.search(draft):
        return "contains medical advice"
    if not draft or len(draft.split()) > 70:
        return "empty or too long"
    return ""
