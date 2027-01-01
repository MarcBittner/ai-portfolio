"""Records the answers once: one saved prompt per version, sent to a Claude model RUNS times.

Usage: python3 scripts/record.py claims-v1 grade-letters-v1 ...   (needs the `claude` command)
"""
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RUNS = 5


def prompt_for(version):
    client = version.split("-")[0]
    cases = json.loads((DATA / "cases" / f"{client}.json").read_text())
    listed = "\n".join(f"{c['id']}: {c['input']}" for c in cases)
    return (DATA / "prompts" / f"{version}.md").read_text() + "\n## Requests\n" + listed + "\n"


def grader_prompt(version, run):
    cases = json.loads((DATA / "cases" / "letters.json").read_text())
    text = (DATA / "recordings" / f"{version}-run{run}.txt").read_text()
    letters = dict(re.findall(r"^### (L\d+)\s*\n(.*?)(?=^### |\Z)", text, re.MULTILINE | re.DOTALL))
    listed = "\n".join(f"### {c['id']}\nBooking: {c['input']}\nLetter: {letters[c['id']].strip()}" for c in cases)
    return (DATA / "prompts" / "grader.md").read_text() + "\n## Letters\n" + listed + "\n"


def ask(prompt):
    command = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]
    done = subprocess.run(command, input=prompt, capture_output=True, text=True, timeout=240, check=True, cwd="/tmp")
    return done.stdout


def record(job):
    name, run, prompt = job
    target = DATA / "recordings" / f"{name}-run{run}.txt"
    if not target.exists():
        target.write_text(ask(prompt))
        print(target.name, flush=True)


def main(versions):
    jobs = []
    for version in versions:
        if version.startswith("grade-"):
            for run in range(1, RUNS + 1):
                prompt = grader_prompt(version.removeprefix("grade-"), run)
                (DATA / "recordings" / f"{version}-run{run}.prompt.txt").write_text(prompt)
                jobs.append((version, run, prompt))
            continue
        prompt = prompt_for(version)
        (DATA / "recordings" / f"{version}.prompt.txt").write_text(prompt)
        jobs += [(version, run, prompt) for run in range(1, RUNS + 1)]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(record, jobs))


if __name__ == "__main__":
    main(sys.argv[1:])
