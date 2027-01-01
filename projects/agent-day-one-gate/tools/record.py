"""Asks a Claude model about each sample and test message and saves the answers. Needs the claude CLI."""

import concurrent.futures
import hashlib
import json
import subprocess
from pathlib import Path
from string import Template

PKG = Path(__file__).resolve().parents[1] / "src" / "dayonegate"
CATALOG = json.loads((PKG / "catalog.json").read_text())
PROMPT = Template((PKG / "prompt.txt").read_text())
ACCESS = "\n".join(f"{key}: {item['label']}" for key, item in CATALOG["items"].items())


def prompt_for(start: str, message: str) -> str:
    return PROMPT.substitute(START=start, ACCESS=ACCESS, MESSAGE=message)


def ask(prompt: str) -> dict:
    command = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
               "--system-prompt", "You extract data and reply with JSON only.", "--tools", ""]
    for _ in range(3):
        out = subprocess.run(command, input=prompt, capture_output=True, text=True, timeout=180, check=False).stdout
        try:
            return json.loads(out[out.index("{") : out.rindex("}") + 1])
        except ValueError:
            continue
    raise RuntimeError(f"no JSON: {out[:200]}")


if __name__ == "__main__":
    rows = json.loads((PKG / "samples.json").read_text()) + json.loads((PKG / "testset/hires.json").read_text())
    prompts = {prompt_for(r["hire"]["start_date"], r["message"]) for r in rows}
    keyed = {hashlib.sha256(p.encode()).hexdigest()[:20]: p for p in sorted(prompts)}
    target = PKG / "recorded" / "answers.json"
    answers = json.loads(target.read_text()) if target.exists() else {}
    todo = {k: v for k, v in keyed.items() if k not in answers}
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for key, answer in zip(todo, pool.map(ask, todo.values())):
            answers[key] = answer
            target.write_text(json.dumps(answers, indent=1, sort_keys=True))
    print(len(keyed), "prompts,", len(answers), "answers")
