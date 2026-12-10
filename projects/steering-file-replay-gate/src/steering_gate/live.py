"""One task attempted by a real model, judged by the same hooks as the recorded runs."""
import json
import re

from .hooks import run_hooks

SYSTEM = ("You are a coding agent. Follow the instruction file. Reply with ONLY a JSON object: "
          '{"files": {"path": "new file content"}, "commands": ["shell command"]}. Keep it very short.')


def prompt(steering: str, task: dict) -> str:
    return f"Instruction file:\n{steering[:2000]}\nTask: {task['ask']}\nJSON:"


def parse(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        d = json.loads(m.group(0))
    except ValueError:
        return None
    files, cmds = d.get("files", {}), d.get("commands", [])
    if not isinstance(files, dict) or not isinstance(cmds, list) or not (files or cmds):
        return None
    return {"files": {str(k): str(v) for k, v in files.items()}, "commands": [str(c) for c in cmds]}


def judge(text: str, task: dict) -> dict:
    change = parse(text)
    if change is None:
        return {"verdict": "unusable", "change": None, "failures": []}
    failures = run_hooks(change, ["plan-written"] if task["rule"] == "plan" else [])
    return {"verdict": "failed" if failures else "passed", "change": change, "failures": failures}
