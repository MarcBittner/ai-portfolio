"""Records Claude's answer to every prompt the app can produce. Each call sees one prompt and nothing else.

Run from the project folder: PYTHONPATH=src python scripts/record.py
"""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor

from signoff import answer, index
from signoff.configs import all_configs
from signoff.manual import pages
from signoff.questions import QUESTIONS

COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
           "--output-format", "json"]


def prompts():
    found = {}
    for c in all_configs():
        chunks = index.build(pages(c["edition"]), c["chunking"], c["size"], c["attach"])
        for q in QUESTIONS:
            text = answer.prompt(q["question"], index.search(chunks, q["question"], c["top_k"]))
            found[answer.key(text)] = text
    return found


def ask(text):
    for _ in range(3):
        done = subprocess.run(COMMAND, check=False, input=text, capture_output=True, text=True, timeout=240,
                              cwd="/tmp")
        if done.returncode == 0:
            reply = json.loads(done.stdout)
            if not reply.get("is_error"):
                return reply["result"].strip()
    raise RuntimeError(done.stdout[-500:] + done.stderr[-500:])


def main():
    wanted = prompts()
    have = answer.recorded()["answers"]
    todo = {k: v for k, v in wanted.items() if k not in have}
    print(len(wanted), "prompts,", len(todo), "to record", flush=True)
    with ThreadPoolExecutor(6) as pool:
        for (k, text), reply in zip(todo.items(), pool.map(ask, todo.values())):
            have[k] = {"prompt": text, "answer": reply}
    kept = {k: have[k] for k in sorted(wanted)}
    answer.RECORDED.write_text(json.dumps({"model": "Claude Sonnet", "answers": kept}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
