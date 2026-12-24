"""Runs every task once on a model and writes data/results-<name>.json.

  python scripts/measure.py local    # qwen2.5:3b on Ollama (OLLAMA_URL, default http://127.0.0.1:11434)
  python scripts/measure.py hosted   # Claude Haiku through the Claude Code CLI
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date
from pathlib import Path

DATA = Path(__file__).parent.parent / "data"
SYSTEM = "You are a coding and operations assistant. Answer in exactly the format asked, with no explanation."


def local(prompt: str) -> str:
    body = {"model": "qwen2.5:3b", "stream": False, "options": {"temperature": 0, "seed": 1, "num_predict": 200},
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]}
    req = urllib.request.Request(os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434") + "/api/chat", json.dumps(body).encode(), {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:  # noqa: S310
        return json.loads(r.read())["message"]["content"]


def hosted(prompt: str) -> str:
    with tempfile.TemporaryDirectory() as empty:
        cmd = ["claude", "-p", "--model", "haiku", "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--system-prompt", SYSTEM]
        return subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=300, check=True, cwd=empty).stdout.strip()


if __name__ == "__main__":
    name = sys.argv[1]
    run, model = {"local": (local, "qwen2.5:3b (Ollama, temperature 0)"), "hosted": (hosted, "Claude Haiku (Claude Code CLI)")}[name]
    out = {"model": model, "measured": date.today().isoformat(), "answers": {}}
    for task in json.loads((DATA / "tasks.json").read_text()):
        start = time.time()
        answer = run(task["prompt"])
        out["answers"][task["id"]] = {"answer": answer[:600], "seconds": round(time.time() - start, 2)}
        print(task["id"], repr(answer[:80]), flush=True)
    (DATA / f"results-{name}.json").write_text(json.dumps(out, indent=1) + "\n")
