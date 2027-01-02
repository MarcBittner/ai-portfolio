"""Ask a Claude model, once, for every prompt that has no recorded answer yet.

Needs the `claude` command line tool. Run: python -m callprep.record dana build aside
"""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

from callprep import corpus, model

COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def ask(prompt):
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(COMMAND, check=False, input=prompt, capture_output=True, text=True, timeout=240, cwd=empty)
    if done.returncode:
        raise RuntimeError(done.stderr[-300:] or done.stdout[-300:])
    model.parse_answer(done.stdout)
    return done.stdout.strip()


def fill(prompts):
    have = model.recordings()
    missing = {model.key(p): p for p in prompts if model.key(p) not in have}
    print(f"{len(missing)} prompts to ask", flush=True)
    failed = 0

    def one(pair):
        key, prompt = pair
        try:
            return {"key": key, "prompt": prompt, "answer": ask(prompt)}
        except Exception as error:  # noqa: BLE001 - report and go on, a rerun asks again
            print(f"failed: {error}", flush=True)
            return None

    with ThreadPoolExecutor(6) as pool, model.RECORDED.open("a") as out:
        for record in pool.map(one, missing.items()):
            if record:
                out.write(json.dumps(record) + "\n")
                out.flush()
            else:
                failed += 1
    model.recordings.cache_clear()
    return failed


def jobs(which):
    """(client name, first name, calls) for every run of the pipeline in one set."""
    if which == "dana":
        dana = corpus.CLIENTS["dana"]
        return [(dana["name"], dana["first_name"], corpus.client_calls("dana", a)) for a in dana["choice"]["answers"]]
    return [(p["client"], p["first_name"], p["calls"]) for p in corpus.pairs(which)]


def main(sets):
    runs = [job for which in sets for job in jobs(which)]
    failed = fill([model.first_prompt(*job) for job in runs])
    second = []
    for name, first, calls in runs:
        if model.key(model.first_prompt(name, first, calls)) not in model.recordings():
            continue
        for item in model.recorded(model.first_prompt(name, first, calls)).get("items", []):
            number, turn_no = item.get("call"), item.get("turn")
            if number not in range(1, len(calls) + 1) or type(turn_no) is not int:
                continue
            # Every proposed claim gets a second reading, also the ones today's rules refuse.
            claim = str(item.get("claim") or "").strip()[:300]
            second.append(model.second_prompt(claim, number, calls[number - 1], turn_no))
    failed += fill(second)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
