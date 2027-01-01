"""Makes the recorded answers once: each from its saved request alone, by `claude -p` with no tools and no settings.

Run from the project folder. It adds what is missing, so a stopped run can be started again.
    python tools/record.py v0 v0-again v1 v2 v3
"""
import datetime
import hashlib
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from helpercheck import company, request, run  # noqa: E402

MODEL = "sonnet"


def ask(text: str, folder: str) -> str:
    body = json.loads(text)
    for attempt in range(3):
        done = subprocess.run(
            ["claude", "-p", "--model", MODEL, "--setting-sources", "", "--strict-mcp-config", "--tools", "",
             "--system-prompt", body["system"]],
            input=body["user"], capture_output=True, text=True, timeout=120, cwd=folder, check=False)
        if done.returncode == 0 and done.stdout.strip():
            return done.stdout.strip()
        print("retry", attempt, done.stderr[-200:], done.stdout[-200:], file=sys.stderr)
    raise RuntimeError("no answer")


def main(versions):
    data = company.load()
    answers, requests = run.recorded()
    todo = []
    for version in versions:
        runs = (4, 5, 6) if version.endswith("-again") else (1, 2, 3)
        sentence = data.sentence(version.removesuffix("-again"))
        for q in data.questions:
            text = request.build(data, q, sentence)
            sha = hashlib.sha256(text.encode()).hexdigest()
            requests[sha] = json.loads(text)
            for n in runs:
                if (sha, n) not in answers:
                    todo.append((sha, n, text, version, q["id"]))
    print(len(todo), "to ask")
    today = datetime.datetime.now(datetime.UTC).date().isoformat()
    folder = tempfile.mkdtemp()
    with (company.HERE / "answers.jsonl").open("a", encoding="utf-8") as out, ThreadPoolExecutor(8) as pool:
        for i, (item, answer) in enumerate(zip(todo, pool.map(lambda t: ask(t[2], folder), todo), strict=True)):
            sha, n, _, version, qid = item
            out.write(json.dumps({"request": sha, "run": n, "first_asked_for": f"{version} {qid}", "answer": answer,
                                  "date": today}, ensure_ascii=False) + "\n")
            out.flush()
            if i % 50 == 0:
                print(i, flush=True)
    used = {sha for sha, _ in run.recorded()[0]}
    kept = {sha: requests[sha] for sha in sorted(used)}
    (company.HERE / "requests.json").write_text(json.dumps(kept, indent=0, ensure_ascii=False) + "\n",
                                                encoding="utf-8")
    (company.HERE / "recording.json").write_text(json.dumps({
        "model": "a Claude model (claude -p --model sonnet)", "date": today,
        "fingerprints": run.fingerprints(data)}, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
