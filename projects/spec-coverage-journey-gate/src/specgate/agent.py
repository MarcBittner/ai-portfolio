"""Spec in, tests and code out. The model gets two attempts, each judged by the gate; the second sees why the
first was refused. If neither passes, the prepared answer runs and is labelled as such."""
from __future__ import annotations

import re
from pathlib import Path

from . import gate, llm
from .tasks import Task


def _rules() -> str:
    for p in (Path(__file__).parents[2] / "AGENTS.md", Path("/app/AGENTS.md")):
        if p.is_file():
            return p.read_text()
    return ""


RULES = _rules()

SYSTEM = (
    "You are a coding agent. Follow the rules file. Reply with exactly two Python code blocks and nothing else: "
    "first the tests (functions named test_*, plain assert, no imports; they call check and screen directly), "
    "then the complete new module defining check and screen."
)


def parse(text: str) -> tuple[str, str] | None:
    blocks = re.findall(r"```(?:python)?[ \t]*\n(.*?)```", text, re.S)
    if len(blocks) < 2:
        return None
    return blocks[0], blocks[1]


def prompt_for(task: Task, feedback: str = "") -> str:
    p = (f"{RULES}\n{task.spec}\n## Current module\n```python\n{task.source}```\n"
         f"## Existing tests (keep them)\n```python\n{task.existing_tests or '# none'}\n```\n")
    if feedback:
        p += f"\nYour last attempt was refused: {feedback}\nFix it.\n"
    return p


def run(task: Task, use_model: bool = True, visitor: str = "") -> dict:
    attempts: list[dict] = []
    note = "" if use_model else "model not requested"
    if use_model and not llm.enabled():
        note = "no model gateway configured"
    elif use_model:
        feedback = ""
        for _ in range(2):
            try:
                reply = llm.chat(SYSTEM, prompt_for(task, feedback), visitor, max_tokens=700)
            except llm.LimitReached as e:
                note = f"shared free model limit reached ({e.args[0]})"
                break
            if reply is None:
                note = "the model did not answer"
                break
            parsed = parse(reply.text)
            if not parsed:
                attempts.append({"source": llm.source_label(reply), "unusable": "reply did not contain two code blocks"})
                feedback = "reply with two python code blocks"
                continue
            tests, code = parsed
            verdict = gate.judge(task, tests, code)
            attempts.append({"source": llm.source_label(reply), "tests": tests, "code": code, **verdict})
            if verdict["merge"]:
                break
            feedback = next(f'{c["check"]}: {c["detail"]}' for c in verdict["checks"] if not c["ok"])
            # hidden checks stay hidden: only say that a boundary was wrong
            if not verdict["checks"][-1]["ok"] and all(c["ok"] for c in verdict["checks"][:-1]):
                feedback = "a boundary case in the spec is handled wrongly"
    if not attempts or not attempts[-1].get("merge"):
        attempts.append({"source": "prepared answer (not a model)", "tests": task.good_tests, "code": task.good_code,
                         **gate.judge(task, task.good_tests, task.good_code)})
    return {"task": task.id, "attempts": attempts, "note": note}
