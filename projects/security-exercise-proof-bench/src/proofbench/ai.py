"""More learner answers. A model or a rule proposes them; the bench runs each one and decides."""
import json
import os
import re
import time

import httpx

from . import sql as q
from .logs import OutOfTime, read_csv
from .prove import Bench, Exercise, Typed, count, my_turn, repair

SYSTEM = (
    "You know how beginners answer SQL exercises about security logs. Write different answers that learners would really type: "
    "some right but written another way, some with a common mistake. SQLite, one SELECT each. "
    'Reply with JSON only: [{"label": "what the learner did, under 12 words", "sql": "..."}]. At most 6 answers.')
MODEL_SECONDS = 25


def gateway(prompt: str) -> tuple[str, str]:
    """Streams nothing: one request, one reply, and a hard end after MODEL_SECONDS."""
    base = os.environ["LLM_GATEWAY_URL"].rstrip("/")
    url = base + ("/chat/completions" if base.endswith("/v1") else "/v1/chat/completions")
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}], "max_tokens": 1500}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"user-agent": "security-exercise-proof-bench"}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = "Bearer " + os.environ["LLM_API_KEY"]
    end, raw = time.monotonic() + MODEL_SECONDS, b""
    with httpx.stream("POST", url, json=body, headers=headers, timeout=httpx.Timeout(MODEL_SECONDS, connect=5)) as r:
        r.raise_for_status()
        for part in r.iter_bytes():
            raw += part
            if time.monotonic() > end or len(raw) > 200_000:
                raise RuntimeError("the reply took too long")
    d = json.loads(raw)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], str(d.get("x_label") or d.get("model") or "language model")[:60]


def parse(reply: str) -> list[Typed]:
    found = re.search(r"\[.*\]", reply, re.DOTALL)
    items = json.loads(found[0]) if found else []
    out = []
    for it in items[:10]:
        if isinstance(it, dict) and isinstance(it.get("sql"), str) and it["sql"].strip():
            label = " ".join(str(it.get("label") or "No description").split())[:120]
            out.append(Typed(label=label, sql=it["sql"][:4000], source="model"))
    return out


def by_rule(ex: Exercise, b: Bench) -> list[Typed]:
    """Answers with two slips at once. Those the checker lets through come first."""
    ref = repair(b) or ex.solution
    shown = b.logs["lesson"].run(ref)
    lesson = lambda s: b.logs["lesson"].run(s).rows
    known = (ref, ex.solution, *(a.sql for a in ex.answers))
    one = q.slips(ref, b.head, b.values(), (shown.columns, ()))
    two = [q.Answer(f"{x.label}. {y.label}", y.sql) for x in one[:12] for y in q.slips(x.sql, b.head, b.values(), (shown.columns, ()))]
    fresh = [a for a in q.unique(two, (*known, *(x.sql for x in one))) if not b.logs["lesson"].run(a.sql).error]
    fresh.sort(key=lambda a: lesson(a.sql) != shown.rows)
    return [Typed(label=a.label[:200], sql=a.sql, source="rule") for a in fresh[:5]]


def pick(ex: Exercise, typed: list[Typed]) -> list[Typed]:
    """The answers that run and repeat none that is there already."""
    with my_turn():
        b = Bench(ex)
        try:
            works = [q.Answer(t.label, t.sql) for t in typed if not b.logs["lesson"].run(t.sql).error]
        finally:
            b.close()
    known = (ex.solution, *(a.sql for a in ex.answers))
    return [Typed(label=a.label, sql=a.sql, source="model") for a in q.unique(works, known)]


def suggest(ex: Exercise, chat=gateway) -> dict:
    head, _ = read_csv(ex.csv, "Lesson log")
    why = "No model is connected"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        prompt = f"Task:\n{ex.task}\n\nTable {ex.table}({', '.join(head)})\n\nModel answer:\n{ex.solution}"
        try:
            reply, name = chat(prompt)
            typed = parse(reply)
            fresh = pick(ex, typed)
            if fresh:
                dropped = len(typed) - len(fresh)
                return {"answers": fresh, "by": "model", "note": f"Written by {name}. {count(len(fresh), 'answer')} kept"
                        + (f", {dropped} dropped because they do not run or repeat one." if dropped else ".")
                        + " The bench ran each one."}
            why = "The model gave no usable answer"
        except (httpx.HTTPError, httpx.InvalidURL, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError,
                OutOfTime):
            why = "The model did not answer"
    with my_turn():
        b = Bench(ex)
        try:
            rule = by_rule(ex, b)
        finally:
            b.close()
    return {"answers": rule, "by": "rule", "note": f"{why}, so these come from a rule: two common mistakes in one answer."
            if rule else f"{why}, and the rule has no new answer for this exercise."}
