"""Ask a Claude model once per question, each from the saved prompt alone, and keep what it said."""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "studyhelper" / "data"


def ask(prompt):
    command = ["claude", "-p", prompt, "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
               "--tools", ""]
    out = subprocess.run(command, capture_output=True, text=True, timeout=240, cwd="/", check=True).stdout
    return json.loads(out[out.index("{") : out.rindex("}") + 1])


def main():
    template = (DATA / "prompt.txt").read_text()
    text = "\n\n".join(
        f"[{s['id']}] {s['title']}\n{s['text']}" for s in json.loads((DATA / "guidelines_fy2027.json").read_text())
    )
    cases = json.loads((DATA / "testset.json").read_text())
    todo = cases["answerable"] + cases["unanswerable"] + [c for c in cases["learner"] if c["id"] != "patient"]
    path = DATA / "recorded.json"
    done = json.loads(path.read_text()) if path.exists() else {}
    todo = [c for c in todo if c["id"] not in done]
    with ThreadPoolExecutor(2) as pool:
        prompts = [template.replace("{TEXT}", text).replace("{QUESTION}", c["question"]) for c in todo]
        for case, reply in zip(todo, pool.map(ask, prompts), strict=True):
            done[case["id"]] = reply
            path.write_text(json.dumps(done, indent=1, ensure_ascii=False) + "\n")
            print(case["id"], flush=True)


if __name__ == "__main__":
    main()
