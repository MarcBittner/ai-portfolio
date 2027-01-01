"""Records a Claude model's answer for each proposal. Run once while building; the app only reads the results."""

import json
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

DATA = pathlib.Path(__file__).resolve().parents[1] / "data"
COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def record(path: pathlib.Path) -> str:
    prompt = (DATA / "prompt.txt").read_text() + path.read_text()
    answer = subprocess.run(COMMAND, input=prompt, capture_output=True, text=True, timeout=240, check=True).stdout
    facts = json.loads(answer[answer.index("{") : answer.rindex("}") + 1])
    (DATA / "recorded" / f"{path.stem}.json").write_text(json.dumps(facts, indent=1) + "\n")
    return path.stem


if __name__ == "__main__":
    wanted = sys.argv[1:]
    paths = [p for p in sorted((DATA / "proposals").glob("*.txt")) if not wanted or p.stem in wanted]
    with ThreadPoolExecutor(2) as pool:
        for name in pool.map(record, paths):
            print(name, flush=True)
