"""The ReAct loop under evaluation: planner -> tool -> observation, until a final
answer or the step budget runs out. Every run returns a full trajectory."""

import json
import random
import time
from dataclasses import dataclass, field

from agent_evals import llm
from agent_evals.planners import (
    Call,
    Final,
    LlmPlanner,
    PlannerInfo,
    RulePlanner,
    SimPlanner,
    Unavailable,
)
from agent_evals.suite import Task
from agent_evals.tools import exec_tool, tool_catalog

SYSTEM_BASE = (
    "You are a tool-using agent. Think, call at most one tool per step, read the "
    "observation, and give a short final answer. Tools:\n")


def est_tokens(text: str) -> int:
    return (len(text) + 3) // 4


@dataclass
class Trajectory:
    calls: list[Call] = field(default_factory=list)
    answer: str = ""
    stop: str = "final"
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    planner: PlannerInfo = field(default_factory=lambda: PlannerInfo("rule"))


def _prompt_text(task: Task, descriptions: str, calls: list[Call]) -> str:
    lines = [SYSTEM_BASE + tool_catalog(descriptions), f"Question: {task.question}"]
    lines += [f"{c.tool}({json.dumps(c.args)}) -> {c.observation}" for c in calls]
    return "\n".join(lines)


def _run_with(task: Task, planner, descriptions: str, max_steps: int) -> Trajectory:
    traj = Trajectory()
    started = time.perf_counter()
    while True:
        traj.tokens_in += est_tokens(_prompt_text(task, descriptions, traj.calls))
        decision = planner.next(traj.calls)
        if isinstance(decision, Final):
            traj.tokens_out += est_tokens(decision.thought + decision.answer)
            traj.answer = decision.answer
            break
        if len(traj.calls) >= max_steps:
            traj.stop = "max_steps"
            break
        traj.tokens_out += est_tokens(decision.thought + json.dumps(decision.args)) + 4
        obs, ok = exec_tool(decision.tool, decision.args)
        traj.calls.append(Call(decision.thought, decision.tool, decision.args, obs, ok))
    traj.latency_ms = (time.perf_counter() - started) * 1000
    return traj


def run_task(task: Task, *, planner: str, max_steps: int, descriptions: str,
             seed: int, run_index: int, cfg_key: str, use_llm: bool = False,
             provider: str | None = "auto") -> Trajectory:
    if planner == "rule":
        traj = _run_with(task, RulePlanner(task), descriptions, max_steps)
        traj.planner = PlannerInfo("rule")
        return traj
    fallbacks: list[str] = []
    if use_llm and llm.resolve_order(provider)[0] != "offline":
        lp = LlmPlanner(task, descriptions, provider, fallbacks)
        try:
            traj = _run_with(task, lp, descriptions, max_steps)
            traj.planner = PlannerInfo("llm", lp.model, lp.used_provider, fallbacks)
            return traj
        except Unavailable:
            pass
    rng = random.Random(f"{seed}|{task.id}|{cfg_key}|{run_index}")
    traj = _run_with(task, SimPlanner(task, descriptions, rng), descriptions, max_steps)
    traj.planner = PlannerInfo("sim", "seeded-stand-in", "offline", fallbacks)
    return traj
