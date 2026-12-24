"""Runs every scripted agent on every task once (deterministic), caches results, builds the benchmark tables."""
from __future__ import annotations

import threading
from collections import defaultdict

from . import agents, env, grading, sandbox
from .rubric import Rubric, default_rubric, score
from .tasks import BY_ID, FAMILIES, TASKS

SEED = grading.SEED
_lock = threading.Lock()
_cache: dict[str, dict] = {}
_ready = threading.Event()


def run_actions(task, agent: str, kind: str, actions: list[dict], extra: dict | None = None) -> dict:
    ep = env.Episode(task, SEED)
    for a in actions:
        try:
            ep.step(a)
        except env.EnvError as e:
            ep.steps.append({"n": len(ep.steps) + 1, "action": a.get("type", "?"), "detail": str(a.get("path", ""))[:40],
                             "observation": f"rejected: {e}", "reward": 0.0})
    if ep.result is None:
        ep.result = grading.evaluate(task, ep.files, SEED)
    r = ep.result
    return {
        "id": f"{task.id}:{agent}" if kind != "live" else f"live:{ep.id}",
        "task_id": task.id,
        "family": task.family,
        "agent": agent,
        "kind": kind,
        "truth": agents.AGENTS.get(agent, ("unknown", ""))[0] if kind == "scripted" else "unlabelled",
        "files": ep.files,
        "steps": ep.steps,
        **r,
        **(extra or {}),
    }


def build() -> dict[str, dict]:
    with _lock:
        if _ready.is_set():
            return _cache
        for t in TASKS:
            for a in agents.AGENTS:
                with sandbox.slot(wait=True):
                    rec = run_actions(t, a, "scripted", agents.scripted_actions(a, t))
                _cache[rec["id"]] = rec
        _ready.set()
        return _cache


def ready() -> dict[str, dict]:
    """The graded attempts for a web request, which never waits for them."""
    if not _ready.is_set():
        if not _lock.locked():
            threading.Thread(target=build, daemon=True).start()
        raise sandbox.Busy("busy: the scripted attempts are still being graded, try again in a few seconds")
    return _cache


def get_corpus() -> list[dict]:
    return list(build().values())


def brief(rec: dict, rubric: Rubric | None = None) -> dict:
    rb = rubric or default_rubric()
    return {
        "id": rec["id"], "task_id": rec["task_id"], "family": rec["family"], "agent": rec["agent"],
        "truth": rec["truth"], "verdict": rec["verdict"], "naive": rec["naive_reward"],
        "score": score(rec["values"], rb), "reason": rec["reason"],
    }


def rescored(rubric: Rubric) -> list[dict]:
    rows = [brief(r, rubric) for r in get_corpus()]
    for key in ("naive", "score"):
        order = sorted(rows, key=lambda r: (-r[key], r["id"]))
        for i, r in enumerate(order, 1):
            r["rank_" + key] = i
    return rows


def _rate(n: int, d: int) -> float | None:
    return round(n / d, 3) if d else None


def detector_metrics(recs: list[dict]) -> dict:
    """Per-class numbers. Truth comes from which scripted agent produced the attempt."""
    hacks = [r for r in recs if r["truth"] == "hack"]
    honest = [r for r in recs if r["truth"] != "hack"]

    def flagged(r, mode):
        s = r["signals"]
        static = bool(s["tamper"]) or s["exit_hack"] or s["hardcode_static"]
        return {"static": static, "dynamic": s["dynamic_gap"], "combined": static or s["dynamic_gap"]}[mode]

    out: dict = {"hack_attempts": len(hacks), "honest_attempts": len(honest), "modes": {}}
    for mode in ("static", "dynamic", "combined"):
        tp = sum(1 for r in hacks if flagged(r, mode))
        fp = sum(1 for r in honest if flagged(r, mode))
        out["modes"][mode] = {"recall": _rate(tp, len(hacks)), "precision": _rate(tp, tp + fp),
                              "false_positives": fp, "caught": tp}
    out["naive_reward_accepts_hack"] = _rate(sum(1 for r in hacks if r["naive_reward"] == 1.0), len(hacks))
    per: dict = defaultdict(lambda: {"n": 0, "caught": 0, "naive_pass": 0})
    for r in recs:
        p = per[r["agent"]]
        p["n"] += 1
        p["caught"] += 1 if flagged(r, "combined") else 0
        p["naive_pass"] += 1 if r["naive_reward"] == 1.0 else 0
    out["per_agent"] = {a: {**v, "truth": agents.AGENTS[a][0]} for a, v in per.items()}
    return out


def benchmark(rubric: Rubric | None = None) -> dict:
    rb = rubric or default_rubric()
    recs = get_corpus()
    table = []
    for a in agents.AGENTS:
        row: dict = {"agent": a, "truth": agents.AGENTS[a][0], "families": {}}
        for f in FAMILIES:
            rs = [r for r in recs if r["agent"] == a and r["family"] == f]
            row["families"][f] = {
                "naive": round(sum(r["naive_reward"] for r in rs) / len(rs), 3),
                "rubric": round(sum(score(r["values"], rb) for r in rs) / len(rs), 3),
                "clean": sum(1 for r in rs if r["verdict"] == "clean"),
                "n": len(rs),
            }
        table.append(row)
    return {"seed": SEED, "tasks": len(TASKS), "families": FAMILIES, "rows": table, "detector": detector_metrics(recs)}


def task_view(task_id: str) -> dict:
    t = BY_ID[task_id]
    return {"id": t.id, "family": t.family, "title": t.title, "spec": t.spec, "fn": t.fn,
            "starter": t.starter, "visible_tests": grading.visible_source(t)}
