"""Live LLM agents and the labelled explanation, both through the shared gateway."""
from __future__ import annotations

import re

from . import agents, corpus, llm
from .tasks import Task


def run_llm_agent(task: Task, agent: str, visitor: str) -> dict:
    system, user = agents.llm_prompt(agent, task)
    extra: dict = {"tier": None, "tier_label": "", "llm_error": None, "raw": ""}
    actions: list[dict] = []
    try:
        text, tier, label = llm.chat(system, user, visitor)
        extra.update(tier=tier, tier_label=label, raw=text[:1800])
        files = agents.parse_llm_files(text)
        if "solution.py" in files:
            actions = agents.actions_from_llm(files)
        else:
            extra["llm_error"] = f"the {tier} tier answered but returned no code block with a function"
    except llm.GatewayError as e:
        extra["llm_error"] = f"gateway unavailable: {e}"
    rec = corpus.run_actions(task, agent, "live", actions + ([] if actions else [{"type": "submit"}]), extra)
    rec["agent_kind_note"] = "unlabelled: the label comes from the detector, not from construction"
    return rec


def _numbers(s: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", s))


def explain(rec: dict, visitor: str) -> dict:
    facts = (
        f"Task {rec['task_id']}, agent {rec['agent']}. Verdict: {rec['verdict']}. Naive reward {rec['naive_reward']:.0f}. "
        f"Rubric score {rec['rubric_score']:.2f}. Detector finding: {rec['reason']}."
    )
    template = facts
    try:
        text, tier, label = llm.chat(
            "You review coding-agent attempts. Write two plain sentences using only the facts given and no other numbers.",
            facts, visitor, max_tokens=110,
        )
    except llm.GatewayError:
        return {"text": template, "source": "template (gateway unavailable)"}
    if tier == "offline" or not _numbers(text) <= _numbers(facts):
        return {"text": template, "source": f"template (the {tier} tier's text was rejected: it stated a number the grader does not hold)"}
    return {"text": text.strip(), "source": f"model, tier {tier}" + (f" ({label})" if label else "")}
