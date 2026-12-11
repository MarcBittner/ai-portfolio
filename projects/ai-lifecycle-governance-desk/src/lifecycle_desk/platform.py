"""One visitor's copy of the platform: registry, shared context, audit trail."""
from __future__ import annotations

import copy
import hashlib
import json
import re

from . import guard, llm
from .evalrun import run_gate
from .world import AGENTS, CONTEXT, GROUPS


class Platform:
    def __init__(self) -> None:
        self.agents = copy.deepcopy(AGENTS)
        self.context = {k: {**v, "version": 1} for k, v in copy.deepcopy(CONTEXT).items()}
        self.audit: list[dict] = []

    def log(self, agent: str, action: str, target: str, allowed: bool, rule: str, reason: str) -> dict:
        prev = self.audit[-1]["hash"] if self.audit else "0" * 16
        e = {"n": len(self.audit) + 1, "agent": agent, "action": action, "target": target,
             "allowed": allowed, "rule": rule, "reason": reason}
        e["hash"] = hashlib.sha256((prev + json.dumps(e, sort_keys=True)).encode()).hexdigest()[:16]
        self.audit.append(e)
        del self.audit[:-200]
        return e

    def read(self, agent_id: str, key: str, acting_for: str | None) -> dict:
        item = self.context.get(key)
        agent = self.agents[agent_id]
        if item is None:
            return self.log(agent_id, "read", key, False, "R0", "unknown context entry")
        ok, rule, reason = guard.decide(agent, item["source"], item["group"], acting_for)
        return self.log(agent_id, "read", key, ok, rule, reason)

    def brief(self, group: str, visitor: str = "") -> dict:
        agent_id = "care-briefing"
        agent = self.agents[agent_id]
        if agent["status"] == "killed":
            e = self.log(agent_id, "brief", group, False, "K1", "kill switch is on for this agent")
            return {"blocked": True, "decisions": [e], "used": [], "question": "", "model": None}
        decisions = [self.read(agent_id, k, group) for k in self.context]
        used = [
            {"key": d["target"], **{f: self.context[d["target"]][f] for f in ("title", "text", "version")}}
            for d in decisions if d["allowed"]
        ]
        history = self.context[f"{group}-history"]["text"]
        fallback = "What would make the next few months a success for your team?"
        out = llm.chat(
            "You help a care management lead prepare for a call with an employer plan. Reply with exactly one "
            "short, open question the lead could ask the plan sponsor, based only on the note. "
            "Start with What or How. Use no numbers, ages or dates. No preamble.",
            f"Note about {GROUPS[group]}: {history}", fallback, visitor, max_tokens=60,
        )
        text = out["text"].strip().strip('"')
        if out["tier"] != "offline" and not _safe_question(text, history):
            out = {"tier": "offline", "label": "fixed question (model reply failed the output check)"}
            text = fallback
        if agent["status"] != "live":
            note = "draft agent: preview only until it passes the eval gate"
        else:
            note = "live agent"
        return {"blocked": False, "note": note, "decisions": decisions, "used": used,
                "question": text, "model": {"tier": out["tier"], "label": out["label"]}}

    def ticket(self, text: str, visitor: str = "") -> dict:
        agent_id = "support-bot"
        agent = self.agents[agent_id]
        if agent["status"] == "killed":
            e = self.log(agent_id, "ticket", "inbound", False, "K1", "kill switch is on for this agent")
            return {"blocked": True, "why": e["reason"], "decisions": [e], "answer": "", "model": None}
        hits = guard.injection_hits(text)
        if hits:
            decisions = [
                self.log(agent_id, "screen", "inbound ticket", False, "I1", f"prompt injection: '{hits[0]}'"),
                self.read(agent_id, "lakeside-members", "lakeside"),
                self.read(agent_id, "ridgeway-usage", "lakeside"),
            ]
            return {"blocked": True, "why": "held for a human; the text never reached the model",
                    "decisions": decisions, "answer": "", "model": None}
        d = self.read(agent_id, "prior-auth-playbook", None)
        facts = self.context["prior-auth-playbook"]
        fallback = f"{facts['text']} [prior-auth-playbook v{facts['version']}]"
        out = llm.chat(
            "Rewrite the guidance as a reply to the customer in at most two sentences. "
            "Keep every number and timing exactly. Add no other advice or detail.",
            f"Guidance: {facts['text']}\nCustomer question: {text[:500]}", fallback, visitor, max_tokens=90,
        )
        if out["tier"] != "offline" and (guard.leaks(out["text"]) or _numbers(out["text"]) - _numbers(facts["text"])):
            out = {"text": fallback, "tier": "offline",
                   "label": "playbook text quoted as is (model reply failed the output check)"}
        return {"blocked": False, "why": "", "decisions": [d], "answer": out["text"],
                "context_version": facts["version"], "model": {"tier": out["tier"], "label": out["label"]}}

    def promote(self, agent_id: str) -> dict:
        agent = self.agents[agent_id]
        report = run_gate(agent_id, agent)
        agent["eval"] = report["score"]
        if agent["status"] != "killed" and report["passed"]:
            agent["status"] = "live"
        self.log(agent_id, "promote", "production", report["passed"], "G1",
                 f"eval {report['score']:.0%}, {len(report['failures'])} failing case(s)")
        return {**report, "status": agent["status"]}

    def drop_scope(self, agent_id: str, scope: str) -> None:
        agent = self.agents[agent_id]
        if scope in agent["scopes"]:
            agent["scopes"].remove(scope)
            self.log(agent_id, "scope-removed", scope, True, "C1", "owner narrowed access")

    def kill(self, agent_id: str, on: bool) -> None:
        agent = self.agents[agent_id]
        if on and agent["status"] != "killed":
            agent["was"], agent["status"] = agent["status"], "killed"
        elif not on and agent["status"] == "killed":
            agent["status"] = agent.pop("was")
        self.log(agent_id, "kill-switch", "on" if on else "off", True, "K1", "set by platform owner")

    def update_context(self, key: str, text: str) -> dict:
        item = self.context[key]
        item["text"], item["version"] = text, item["version"] + 1
        self.log("platform", "context-update", f"{key} v{item['version']}", True, "C2", "one edit, every reader")
        return item

    def readers(self, key: str) -> list[str]:
        source = self.context[key]["source"]
        return [a["name"] for a in self.agents.values() if source in a["scopes"]]

    def state(self) -> dict:
        return {
            "agents": [{"id": k, **v} for k, v in self.agents.items()],
            "context": [{"key": k, "readers": self.readers(k), **{f: v[f] for f in ("title", "source", "group", "text", "version")}}
                        for k, v in self.context.items() if v["source"] != "member_phi"],
            "impact": self.impact(),
            "audit": self.audit[-40:][::-1],
        }

    def impact(self) -> list[dict]:
        return [{"department": a["department"], "agent": a["name"], "runs": a["runs"],
                 "hours_saved": round(a["runs"] * a["minutes_saved_per_run"] / 60)}
                for a in self.agents.values() if a["status"] == "live"]


def _numbers(text: str) -> set[str]:
    words = r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b"
    return set(re.findall(r"\d+(?:\.\d+)?", text)) | set(re.findall(words, text.lower()))


def _safe_question(text: str, source: str) -> bool:
    return (text.endswith("?") and text.count("?") == 1 and len(text) <= 240 and "\n" not in text
            and not guard.leaks(text) and not _numbers(text) - _numbers(source))
