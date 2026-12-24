"""Orchestration: attempts -> verdicts -> corrections -> records, the benchmark and its cache."""

import contextlib
import hashlib
import json
import threading
import time

from dataset_builder import dataset, grader, llm_client, mutate
from dataset_builder.screen import screen
from dataset_builder.tasks import BY_ID, PROFILE_NOTE, PROFILES, TASKS, Task, attempt_code, hidden_cases

DEFAULT_SEED = 7
CHECK_SECONDS = 15.0
_GRADING = threading.BoundedSemaphore(2)
_lock = threading.Lock()
_cache: dict[int, dict] = {}


class Busy(Exception):
    """Every grading slot is taken; a visitor's request is answered at once instead of holding a web thread."""


@contextlib.contextmanager
def _slot(wait: bool = False):
    if not _GRADING.acquire(blocking=wait):
        raise Busy
    try:
        yield
    finally:
        _GRADING.release()


def attempt_record(
    task: Task, code: str, source: dict, seed: int, llm_rationale: bool = False, wait: bool = False
) -> dict:
    with _slot(wait):
        verdict = grader.grade(task, code, seed)
        corr = grader.correction(task, code, seed)
    rationale = {"text": dataset.template_rationale(verdict["pattern"], verdict["detail"]),
                 "source": "template"}
    if llm_rationale and verdict["pattern"] != "pass":
        reply, _ = llm_client.chat(
            llm_client.rationale_messages(task, code, verdict["pattern"], verdict["detail"]),
            llm_client.RATIONALE_TOKENS)
        text = (reply or {}).get("text", "").strip()
        if 10 <= len(text) <= 400:
            rationale = {"text": text, "source": "llm"}
    rec = dataset.make_record(task, code, source, verdict, corr, rationale)
    return rec


def scripted(task_id: str, profile: str, seed: int = DEFAULT_SEED, wait: bool = False) -> dict:
    task = BY_ID[task_id]
    return attempt_record(task, attempt_code(task, profile),
                          {"kind": "scripted", "name": profile, "tier": None}, seed, wait=wait)


def llm_attempt(task_id: str, seed: int = DEFAULT_SEED) -> dict:
    task = BY_ID[task_id]
    reply, why = llm_client.chat(llm_client.attempt_messages(task), llm_client.ATTEMPT_TOKENS)
    if reply is None:
        return {"available": False,
                "reason": f"No model answered ({why}). Nothing was substituted: use a scripted profile instead."}
    code = llm_client.extract_code(reply["text"])
    label = f"{reply['tier']}: {reply['model']}" + (f" ({reply['label']})" if reply["label"] else "")
    rec = attempt_record(task, code, {"kind": "llm", "name": reply["model"] or "gateway", "tier": reply["tier"]},
                         seed, llm_rationale=True)
    return {"available": True, "tier_label": label, "record": rec}


def author_task(fn: str, reference: str, cases: list[dict]) -> Task:
    return Task(id="custom", family="author", title="Custom task", prompt="(author-defined)", fn=fn,
                reference=reference, visible=cases, edges=[], gen=None, attempts={})


def author_check(fn: str, reference: str, cases: list[dict]) -> dict:
    from dataset_builder import sandbox
    _, problem = screen(reference)
    if problem:
        return {"ok": False, "problem": problem}
    deadline = time.monotonic() + CHECK_SECONDS
    with _slot():
        res = sandbox.run_cases(reference, fn, cases)
        if res["load_error"]:
            return {"ok": False, "problem": res["load_error"]}
        failing = [i for i, c in enumerate(res["cases"]) if not c["ok"]]
        strength = mutate.strength(reference, fn, cases, [], reference, deadline) if not failing else None
    return {"ok": not failing, "failing_cases": failing,
            "problem": None if not failing else "the reference does not pass its own tests", "strength": strength}


def author_grade(fn: str, reference: str, cases: list[dict], attempt: str, seed: int = DEFAULT_SEED) -> dict:
    task = author_task(fn, reference, cases)
    return attempt_record(task, attempt, {"kind": "author", "name": "pasted", "tier": None}, seed)


def _compute(seed: int) -> dict:
    records, rows, strengths = [], [], {}
    for task in TASKS:
        for profile in PROFILES:
            rec = scripted(task.id, profile, seed, wait=True)
            records.append(rec)
            v = rec["verdict"]
            rows.append({"task_id": task.id, "family": task.family, "profile": profile,
                         "pattern": v["pattern"], "naive_pass": v["naive_pass"],
                         "hardened_pass": v["hardened_pass"]})
        hidden = [c for c in hidden_cases(task, seed)]
        with _slot(wait=True):
            strengths[task.id] = mutate.strength(task.reference, task.fn, task.visible, hidden, task.reference)
    q = dataset.quality(rows)
    for tid, s in strengths.items():
        q["by_task"][tid]["test_strength"] = s
    q["test_strength"] = {
        "mutants": sum(s["mutants"] for s in strengths.values()),
        "visible_only": sum(s["killed_by_visible"] for s in strengths.values()),
        "with_hidden": sum(s["killed_by_all"] for s in strengths.values()),
    }
    digest = hashlib.sha256(json.dumps([rows, q["test_strength"]], sort_keys=True).encode()).hexdigest()[:12]
    return {"seed": seed, "digest": digest, "rows": rows, "quality": q, "records": records,
            "profiles": PROFILE_NOTE}


def benchmark(seed: int = DEFAULT_SEED) -> dict:
    """Computed by one thread at a time; a caller that would have to queue gets Busy."""
    if done := _cache.get(seed):
        return done
    if not _lock.acquire(blocking=False):
        raise Busy
    try:
        if seed not in _cache:
            if len(_cache) >= 6:
                _cache.pop(next(iter(_cache)))
            _cache[seed] = _compute(seed)
        return _cache[seed]
    finally:
        _lock.release()


def failures_jsonl(seed: int = DEFAULT_SEED) -> str:
    recs = [r for r in benchmark(seed)["records"] if not r["verdict"]["hardened_pass"]]
    return dataset.to_jsonl(recs)


def all_jsonl(seed: int = DEFAULT_SEED) -> str:
    return dataset.to_jsonl(benchmark(seed)["records"])
