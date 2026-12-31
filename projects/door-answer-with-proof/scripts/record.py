"""Ask a Claude model every question with every set of evidence the page offers, once, and save the replies.

Needs the `claude` command. Only missing answers are asked, so a stopped run can be started again.
"""
import itertools
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from doorproof import prompt  # noqa: E402

DATA = prompt.ROOT / "data"
OUT = DATA / "answers.json"


def wanted() -> dict[str, tuple[str, list[str]]]:
    jobs = {}
    for q in json.loads((DATA / "questions.json").read_text()):
        for n in range(1, len(q["evidence"]) + 1):
            for chosen in itertools.combinations(q["evidence"], n):
                jobs[prompt.key(q["text"], list(chosen))] = (q["text"], list(chosen))
    for t in json.loads((DATA / "testset.json").read_text()):
        jobs[prompt.key(t["text"], t["evidence"])] = (t["text"], t["evidence"])
    return jobs


def ask(question: str, evidence: list[str]) -> tuple[dict, str]:
    content = []
    for kind, value in prompt.parts(question, [s for s in prompt.SOURCES if s in evidence]):
        if kind == "text":
            content.append({"type": "text", "text": value})
        else:
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": value}})
    message = json.dumps({"type": "user", "message": {"role": "user", "content": content}})
    run = subprocess.run(
        ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
         "--system-prompt", prompt.SYSTEM, "--input-format", "stream-json", "--output-format", "stream-json",
         "--verbose"],
        input=message + "\n", capture_output=True, text=True, timeout=240, check=True)
    events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
    result = next(e for e in events if e["type"] == "result")
    model = next((e["message"]["model"] for e in events if e["type"] == "assistant"), "")
    return prompt.parse(result["result"]), model


if __name__ == "__main__":
    saved = json.loads(OUT.read_text()) if OUT.exists() else {"model": "", "answers": {}}
    todo = {k: v for k, v in wanted().items() if k not in saved["answers"]}
    if len(sys.argv) > 1:  # try a few first
        todo = dict(list(todo.items())[: int(sys.argv[1])])
    print(len(todo), "to ask")
    with ThreadPoolExecutor(4) as pool:
        futures = {pool.submit(ask, *v): k for k, v in todo.items()}
        for done in as_completed(futures):
            try:
                reply, model = done.result()
            except Exception as error:  # noqa: BLE001 - report and leave it for the next run
                print("failed", futures[done], error)
                continue
            saved["answers"][futures[done]] = reply
            saved["model"] = "Claude" if model.startswith("claude") else model
            OUT.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n")
    print(len(saved["answers"]), "saved")
