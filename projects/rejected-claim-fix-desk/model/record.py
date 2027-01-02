"""Saves one prompt per bill and records a Claude model's answer to it, each on its own.

Run from the project folder: python3 model/record.py bills_working.json
Bills that already have an answer are left alone.
"""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from claimfix.data import DATA  # noqa: E402
from claimfix.prompts import build_prompt  # noqa: E402

COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def record(bill):
    prompt_file = DATA / "prompts" / f"{bill['id']}.txt"
    answer_file = DATA / "answers" / f"{bill['id']}.txt"
    if answer_file.exists():
        return "kept"
    prompt_file.write_text(build_prompt(bill))
    done = subprocess.run(COMMAND, input=prompt_file.read_text(), capture_output=True, text=True, timeout=240,
                          cwd="/", check=False)
    if done.returncode or not done.stdout.strip():
        return "failed"
    answer_file.write_text(done.stdout)
    return "recorded"


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(record, json.loads((DATA / sys.argv[1]).read_text())))
    print({r: results.count(r) for r in set(results)})
