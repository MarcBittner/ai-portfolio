"""Asks a Claude model once about each letter and keeps prompt and answer, never edited.

Run while building: python -m truckentry.record <data folder>
"""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .data import build
from .read import RECORDED, key_of, letter_text, load_recorded, prompt_for

COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def ask(prompt: str) -> str:
    done = subprocess.run(COMMAND, input=prompt, capture_output=True, text=True, timeout=180, check=True)
    return done.stdout.strip()


def main(folder: Path) -> None:
    world = build(folder)
    recorded = load_recorded()
    prompts = {}
    for item in world["past"] + world["stream"]:
        if item["layout"] == "letter":
            prompt = prompt_for(letter_text(folder / f"{item['id']}.pdf")[0])
            prompts[key_of(prompt)] = prompt
    missing = [k for k in prompts if k not in recorded]
    print(f"{len(prompts)} letters, {len(missing)} to ask", flush=True)
    with ThreadPoolExecutor(6) as pool:
        for key, answer in zip(missing, pool.map(lambda k: ask(prompts[k]), missing), strict=True):
            recorded[key] = {"prompt": prompts[key], "answer": answer}
    kept = {k: recorded[k] for k in sorted(prompts)}
    RECORDED.write_text(json.dumps(kept, indent=1) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
