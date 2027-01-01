"""Records the model's queries and answers once, each from its prompt alone, in mixed order.

The process that asks the model never sees the right answers: it builds a prompt, sends it and stores the reply beside the prompt's SHA-256.
Run: python scripts/record_answers.py (needs the `claude` command line tool). A prompt that already has a reply is not sent again.
"""

import json
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from helperpick import sqlrun, ways  # noqa: E402

COMMAND = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]
# Name the model with RECORD_MODEL, or the tool's own default answers.
if os.environ.get("RECORD_MODEL"):
    COMMAND += ["--model", os.environ["RECORD_MODEL"]]
TARGET = ways.DATA / "recorded.json"


def ask(prompt):
    with tempfile.TemporaryDirectory() as empty:
        for _ in range(3):
            done = subprocess.run(COMMAND, input=prompt, capture_output=True, text=True, timeout=120, cwd=empty)
            if done.returncode == 0 and done.stdout.strip():
                return done.stdout.strip()
    raise RuntimeError(done.stderr or done.stdout)


def record(book, kind, wanted):
    todo = [(key, prompt) for key, prompt in wanted.items() if book[kind].get(key, {}).get("prompt_sha256") != ways.sha(prompt)]
    random.Random(1).shuffle(todo)
    print(f"{kind}: {len(todo)} to record", flush=True)
    with ThreadPoolExecutor(4) as pool:
        jobs = {pool.submit(ask, prompt): (key, prompt) for key, prompt in todo}
        for done in as_completed(jobs):
            key, prompt = jobs[done]
            book[kind][key] = {"prompt_sha256": ways.sha(prompt), "prompt": prompt, "text": done.result()}
            TARGET.write_text(json.dumps(book, indent=0, sort_keys=True) + "\n")
    book[kind] = {k: v for k, v in book[kind].items() if k in wanted}
    TARGET.write_text(json.dumps(book, indent=0, sort_keys=True) + "\n")


def main():
    book = json.loads(TARGET.read_text()) if TARGET.exists() else {"queries": {}, "answers": {}}
    ids = [q["id"] for q in ways.questions()]
    record(book, "queries", {i: ways.query_prompt(i) for i in ids})
    ways.load.cache_clear()
    wanted = {}
    for qid in ids:
        for way in (1, 2, 3):
            result = None
            if way == 3:
                sql = ways.sql_of(book["queries"][qid]["text"])
                if sql:
                    try:
                        result = sqlrun.run(sql)
                    except sqlrun.Refused as refusal:
                        result = {"refused": str(refusal)}
            wanted[f"{qid}:{way}"] = ways.prompt(qid, way, ways.find(qid, way), result)
    record(book, "answers", wanted)


if __name__ == "__main__":
    main()
