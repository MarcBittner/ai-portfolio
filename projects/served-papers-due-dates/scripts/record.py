"""Record the readings once, while building: one call for each set of papers, from the prompt alone.

    python scripts/record.py [name ...]
"""

import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from duedates import readings, schema  # noqa: E402

DATA = readings.DATA
CALL = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def sets() -> dict[str, tuple[str, list[dict]]]:
    sample = json.loads((DATA / "sample.json").read_text())
    out = {"sample": (sample["case"], sample["papers"])}
    for key, item in sample["next"].items():
        out[key] = (sample["case"], [item["paper"]])
    for path in sorted((DATA / "bundles").glob("*.json")):
        out[path.stem] = (sample["case"], json.loads(path.read_text())["papers"])
    return out


def ask(text: str) -> str:
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(CALL, input=text, capture_output=True, text=True, timeout=200, cwd=empty, check=True)
    return done.stdout.strip()


def record(item) -> str:
    name, (case, papers) = item
    text = readings.prompt(case, papers)
    answers = [ask(text)]
    if schema.parse(answers[0]) is None:
        answers.append(ask(text))
    body = {"recorded_on": date.today().isoformat(), "by": "a Claude model", "answers": answers}
    (DATA / "readings" / f"{name}.json").write_text(json.dumps(body, indent=1) + "\n")
    return f"{name}: {len(answers)} answer(s)"


if __name__ == "__main__":
    todo = {k: v for k, v in sets().items() if not sys.argv[1:] or k in sys.argv[1:]}
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(record, todo.items()):
            print(line, flush=True)
