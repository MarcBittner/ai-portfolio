"""Record a Claude model's reading of every made-up report, one report per call, from the saved prompt alone."""

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "summarycheck" / "data"
OUT = DATA / "readings.json"


def reports():
    for name in ("demo.txt", "eval.txt"):
        for block in re.split(r"^== ", (DATA / name).read_text(), flags=re.M)[1:]:
            lines = block.strip().splitlines()
            rid = lines[0].split(" | ")[0]
            counts = {"F": 0, "S": 0}
            body = []
            for line in lines[1:]:
                kind, text = line.split(": ", 1)
                counts[kind] += 1
                body.append(f"{kind}{counts[kind]}: {text}")
            yield rid, body


def read(item):
    rid, body = item
    for _ in range(3):
        out = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
             "--system-prompt", (DATA / "prompt.txt").read_text()],
            input="\n".join(body), capture_output=True, text=True, timeout=240, cwd="/tmp",
        ).stdout.strip()
        try:
            answer = json.loads(re.sub(r"^```(json)?|```$", "", out).strip())
            if all(line.split(":")[0] in answer for line in body):
                return rid, {line.split(": ", 1)[1]: answer[line.split(":")[0]] for line in body}
        except ValueError:
            pass
        print("retry", rid, out[:200], file=sys.stderr)
    raise SystemExit(f"no answer for {rid}")


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        got = dict(pool.map(read, reports()))
    OUT.write_text(json.dumps(got, indent=1, sort_keys=True) + "\n")
    print(len(got), "reports recorded")
