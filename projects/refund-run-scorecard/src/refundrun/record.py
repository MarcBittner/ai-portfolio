"""Made the recorded answers: runs every combination of settings with Claude Code as the model.

    python -m refundrun.record

Each call is one run of the `claude` command with no tools, no settings files and no MCP servers.
Prompt caching is off, so the cost the command reports depends only on the tokens of that call.
The model may think before it answers; the command counts that as output.
Answers already in recorded.json are kept, so an interrupted recording goes on.
"""

import itertools
import json
import os
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import context, harness, model

COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
           "--no-session-persistence", "--output-format", "json", "--system-prompt"]
ENV = {"DISABLE_PROMPT_CACHING": "1"}


def ask(system: str, prompt: str, cwd: str) -> dict:
    proc = subprocess.run([*COMMAND, system], input=prompt, capture_output=True, text=True, timeout=180,
                          cwd=cwd, env=os.environ | ENV, check=True)
    out = json.loads(proc.stdout)
    if out.get("is_error"):
        raise RuntimeError(out.get("result"))
    usage = out["usage"]
    return {"text": out["result"], "cost_usd": out["total_cost_usd"], "output_tokens": usage["output_tokens"],
            "input_tokens": usage["input_tokens"] + usage["cache_read_input_tokens"]
            + usage["cache_creation_input_tokens"]}


class Recorder:
    def __init__(self, cwd: str):
        self.cwd = cwd
        self.calls = model.Recorded().calls
        self.used: set[str] = set()
        self.lock = threading.Lock()
        self.asking: dict[str, threading.Lock] = {}

    def __call__(self, system: str, prompt: str) -> dict:
        key = model.key(system, prompt)
        with self.lock:
            self.used.add(key)
            one_at_a_time = self.asking.setdefault(key, threading.Lock())
        # Two runs can need the same prompt at once: only the first asks, so both go on from one answer.
        with one_at_a_time:
            if key not in self.calls:
                call = ask(system, prompt, self.cwd) | {"prompt": prompt}
                with self.lock:
                    self.calls[key] = call
                    self.save()
        return self.calls[key]

    def save(self, baseline: dict | None = None, keep: set[str] | None = None) -> None:
        old = json.loads(model.FILE.read_text()) if model.FILE.exists() else {}
        calls = {k: v for k, v in sorted(self.calls.items()) if keep is None or k in keep}
        model.FILE.write_text(json.dumps(
            {"command": COMMAND + ["<system>"], "env": ENV, "system": context.SYSTEM,
             "baseline": baseline or old.get("baseline"), "calls": calls}, indent=1) + "\n")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        recorder = Recorder(tmp)
        # How many input tokens the command adds by itself: a call whose prompt is one character.
        base = ask(context.SYSTEM, ".", tmp)
        combos = [(s, list(c)) for s in harness.SETTINGS for n in range(4)
                  for c in itertools.combinations(harness.CRITERIA, n)]

        def one(index_combo):
            index, (setting, criteria) = index_combo
            folder = Path(tmp) / str(index)
            folder.mkdir()
            harness.run(folder, harness.new_run(folder, setting, criteria), recorder)
            print("recorded", setting, criteria, flush=True)

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(one, enumerate(combos)))
        recorder.save(baseline={"input_tokens": base["input_tokens"]}, keep=recorder.used)
        print(len(recorder.used), "calls")


if __name__ == "__main__":
    main()
