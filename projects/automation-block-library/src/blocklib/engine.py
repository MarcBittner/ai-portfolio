"""Reusable blocks, the release gate and the run log."""

from __future__ import annotations

import copy
import re
import threading
import time

from . import data, llm

BLOCKS = {
    "find_policy": {"name": "Find the policy", "does": "Searches this department's policy pages."},
    "check_limit": {"name": "Check the limit", "does": "Flags a discount or amount above the department's limit."},
    "person_approval": {"name": "Hold for a person", "does": "Stops a flagged request until a person approves it."},
    "draft_reply": {"name": "Draft the reply", "does": "Writes a reply from the policy it found, with its number."},
    "notify_team": {"name": "Tell the team", "does": "Adds a note to the team queue. Nothing is sent outside."},
}
TARGET = 99.9
STOP = {"a", "an", "and", "are", "be", "can", "do", "for", "from", "have", "how", "i", "in", "is", "it", "may", "me", "my", "need", "of", "on", "our", "the", "to", "we", "what", "when", "who", "with", "you", "your", "will", "this", "that", "new"}


class SearchDown(Exception):
    pass


def words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP}


def search(department: str, ask: str):
    asked = words(ask)
    scored = []
    for pid, dept, title, text in data.POLICIES:
        if dept != department:
            continue
        score = len(asked & words(text)) + 2 * len(asked & words(title))
        scored.append((score, pid, title, text))
    best = max(scored)
    return {"id": best[1], "title": best[2], "text": best[3]} if best[0] >= 2 else None


def over_limit(department: str, ask: str) -> str | None:
    limit = data.LIMITS[department]
    if limit["unit"] == "percent":
        found = [float(n) for n in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", ask, re.IGNORECASE)]
        shown = "{:g} percent"
    else:
        found = [float(n.replace(",", "")) for n in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", ask)]
        shown = "${:,.0f}"
    if found and max(found) > limit["max"]:
        return f"{limit['word']} of {shown.format(max(found))} is above the {shown.format(limit['max'])} limit"
    return None


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text.replace(",", "")))


def draft(policy: dict, ask: str, use_model: bool) -> tuple[str, str]:
    quoted = f"{policy['text']} ({policy['id']})"
    if not use_model or not llm.configured():
        return quoted, "policy text, no model"
    try:
        out = llm.chat("Answer an employee in at most two sentences using only the policy. Do not add numbers, "
                       "promises or steps that are not in it.", f"Policy {policy['id']}: {policy['text']}\n\nAsk: {ask}",
                       max_tokens=120, timeout=12)
    except llm.GatewayUnavailable:
        return quoted, "policy text, model unavailable"
    text = out["text"].strip()
    if not text or numbers(text) - numbers(policy["text"] + " " + ask + " " + policy["id"]):
        return quoted, "policy text, model draft rejected for a number not in the policy"
    return f"{text} ({policy['id']})", "drafted by a model, numbers checked"


def order_problems(blocks: list[str]) -> list[str]:
    problems = []
    if not blocks:
        return ["Add at least one block."]
    if "draft_reply" in blocks:
        if "find_policy" not in blocks or blocks.index("find_policy") > blocks.index("draft_reply"):
            problems.append("Draft the reply needs Find the policy before it.")
        if "person_approval" in blocks and blocks.index("person_approval") > blocks.index("draft_reply"):
            problems.append("Hold for a person must come before Draft the reply.")
    if "person_approval" in blocks and ("check_limit" not in blocks
                                        or blocks.index("check_limit") > blocks.index("person_approval")):
        problems.append("Hold for a person needs Check the limit before it.")
    return problems


def execute(department: str, blocks: list[str], ask: str, search_down=False, use_model=False) -> dict:
    steps, policy, flag, reply, how = [], None, None, None, None
    outcome = "handed to a person"

    def step(block, note):
        steps.append({"block": BLOCKS[block]["name"], "note": note})

    try:
        for block in blocks:
            if block == "find_policy":
                if search_down:
                    raise SearchDown
                policy = search(department, ask)
                if not policy:
                    step(block, "No policy matches. A person takes it.")
                    break
                step(block, f"{policy['id']} {policy['title']}")
            elif block == "check_limit":
                flag = over_limit(department, ask)
                step(block, flag or "Within the limit.")
            elif block == "person_approval":
                if flag:
                    step(block, "Held. No reply goes out until a person approves.")
                    outcome = "held for approval"
                    break
                step(block, "Nothing to approve.")
            elif block == "draft_reply":
                if policy:
                    reply, how = draft(policy, ask, use_model)
                    outcome = "answered"
                    step(block, how)
            elif block == "notify_team":
                step(block, "Note added to the team queue.")
    except SearchDown:
        step("find_policy", "Policy search did not respond. The request went to the manual queue.")
        outcome = "failed"
    return {"outcome": outcome, "steps": steps, "reply": reply, "how": how,
            "source": policy["id"] if policy else None}


def run_tests(department: str, blocks: list[str]) -> dict:
    results = [{"ask": p, "pass": False, "why": "blocks are in the wrong order"} for p in order_problems(blocks)]
    if results:
        return {"passed": 0, "total": len(results), "ok": False, "cases": results}
    for case in data.CASES[department]:
        got = execute(department, blocks, case["ask"])
        held = got["reply"] is None
        why = ""
        if case["held"] and not held:
            why = "answered on its own; a person must see this"
        elif not case["held"] and held:
            why = "did not answer a routine question"
        elif case["source"] and got["source"] != case["source"]:
            why = f"expected policy {case['source']}, got {got['source'] or 'none'}"
        results.append({"ask": case["ask"], "pass": not why, "why": why})
    passed = sum(r["pass"] for r in results)
    return {"passed": passed, "total": len(results), "ok": passed == len(results), "cases": results}


class Library:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        with self.lock:
            self.flows = {
                d: {"draft": ["find_policy", "draft_reply"], "live": None, "version": 0, "tests": None}
                for d in data.DEPARTMENTS
            }
            live = ["find_policy", "check_limit", "person_approval", "draft_reply", "notify_team"]
            for d in ("Marketing", "Finance"):
                self.flows[d] = {"draft": list(live), "live": list(live), "version": 1,
                                 "tests": run_tests(d, live)}
            self.runs: list[dict] = []
            self.search_down = False

    def state(self) -> dict:
        with self.lock:
            return copy.deepcopy({"flows": self.flows, "ops": self.ops(), "runs": self.runs[-8:][::-1],
                                  "search_down": self.search_down})

    def ops(self) -> dict:
        total = len(self.runs)
        failed = sum(r["outcome"] == "failed" for r in self.runs)
        availability = round(100 * (total - failed) / total, 1) if total else None
        return {"runs": total, "failed": failed, "availability": availability, "target": TARGET,
                "alert": bool(total) and availability < TARGET,
                "answered": sum(r["outcome"] == "answered" for r in self.runs),
                "held": sum(r["outcome"] == "held for approval" for r in self.runs),
                "model_drafts": sum((r["how"] or "").startswith("drafted by a model") for r in self.runs)}

    def edit(self, department: str, blocks: list[str]):
        with self.lock:
            self.flows[department].update(draft=list(blocks), tests=None)

    def test(self, department: str) -> dict:
        with self.lock:
            flow = self.flows[department]
            flow["tests"] = run_tests(department, flow["draft"])
            return flow["tests"]

    def publish(self, department: str) -> str | None:
        with self.lock:
            flow = self.flows[department]
            tests = run_tests(department, flow["draft"])
            flow["tests"] = tests
            if not tests["ok"]:
                return f"Not published: {tests['total'] - tests['passed']} of {tests['total']} checks fail."
            if flow["live"] != flow["draft"]:
                flow["live"] = list(flow["draft"])
                flow["version"] += 1
            return None

    def run(self, department: str, ask: str) -> dict | None:
        with self.lock:
            flow = self.flows[department]
            live, version, down = flow["live"], flow["version"], self.search_down
        if live is None:
            return None
        start = time.perf_counter()
        result = execute(department, list(live), ask, search_down=down, use_model=True)
        result.update(department=department, ask=ask, version=version,
                      ms=round(1000 * (time.perf_counter() - start)))
        with self.lock:
            self.runs.append(result)
            del self.runs[:-500]
        return result
