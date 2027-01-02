"""Ask a model for every saved prompt, at most ten prompts to one fresh reader, through the `claude` CLI.

The reader gets the prompts, their ids and the form of the reply. It gets no tools, no settings and no
file of this project, so no right answer and no check can reach it.
"""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from faultpart import readers

MODELS = {"small": "haiku", "large": "opus"}
PER_READER = 10
SYSTEM = "You answer each task on its own, from its own text only."


def batches(prompts):
    ordered = sorted(prompts)
    return [ordered[i:i + PER_READER] for i in range(0, len(ordered), PER_READER)]


def ask(size, keys, prompts):
    tasks = "\n\n".join(f"=== TASK {k[:10]} ===\n{prompts[k]}" for k in keys)
    message = (f"Below are {len(keys)} separate tasks. Reply with exactly one line per task and nothing else: "
               f"the task id, a space, then the JSON object the task asks for.\n\n{tasks}")
    with tempfile.TemporaryDirectory() as empty:
        out = subprocess.run(
            ["claude", "-p", "--model", MODELS[size], "--setting-sources", "", "--strict-mcp-config",
             "--tools", "", "--system-prompt", SYSTEM, "--output-format", "json"],
            input=message, capture_output=True, text=True, timeout=280, cwd=empty, check=True)
    data = json.loads(out.stdout)
    used = sorted(data["modelUsage"], key=lambda m: -data["modelUsage"][m]["outputTokens"])
    return data["result"], used[0]


def main():
    prompts = json.loads((readers.DATA / "prompts.json").read_text())
    jobs = [(size, keys) for size in MODELS for keys in batches(prompts)]
    with ThreadPoolExecutor(4) as pool:
        done = list(pool.map(lambda j: ask(*j, prompts), jobs))
    recorded = {size: {"model": "", "date": date.today().isoformat(), "replies": {}, "raw": []}
                for size in MODELS}
    for (size, keys), (text, model) in zip(jobs, done, strict=True):
        entry = recorded[size]
        entry["model"] = model
        entry["raw"].append(text)
        lines = dict(line.strip().split(" ", 1) for line in text.splitlines() if " {" in line)
        for key in keys:
            if key[:10] in lines:
                entry["replies"][key] = lines[key[:10]]
            else:
                print("no line for", size, key[:10], file=sys.stderr)
    (readers.DATA / "recorded.json").write_text(json.dumps(recorded, indent=1) + "\n")
    for size, entry in recorded.items():
        print(size, entry["model"], len(entry["replies"]), "of", len(prompts))


if __name__ == "__main__":
    main()
