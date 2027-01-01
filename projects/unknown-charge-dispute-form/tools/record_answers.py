"""Ask a Claude model once for each message and keep the answers. Run while building, never by the app."""
import concurrent.futures
import hashlib
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from dispute_form.masking import mask  # noqa: E402

PROMPT = (ROOT / "data/prompt.txt").read_text()


def ask(masked):
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(
            ["claude", "-p", PROMPT + masked, "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
             "--tools", ""],
            capture_output=True, text=True, timeout=120, cwd=empty, stdin=subprocess.DEVNULL, check=True)
    reply = done.stdout
    return json.loads(reply[reply.index("{"):reply.rindex("}") + 1])


def main(files):
    out = ROOT / "data/answers.json"
    answers = json.loads(out.read_text())["answers"] if out.exists() else {}
    todo = {}
    for name in files:
        for case in json.loads((ROOT / "data" / name).read_text()):
            masked, _ = mask(case["text"], case["accounts"], case["member_number"])
            key = hashlib.sha256(masked.encode()).hexdigest()
            if key not in answers:
                todo[key] = masked
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        futures = {pool.submit(ask, text): key for key, text in todo.items()}
        for future in concurrent.futures.as_completed(futures):
            try:
                answers[futures[future]] = future.result()
            except Exception as error:  # a failed call is reported and asked again on the next run
                print("failed:", type(error).__name__, error, file=sys.stderr)
            out.write_text(json.dumps({"model": "Claude Sonnet", "recorded": "January 1, 2027",
                                       "answers": dict(sorted(answers.items()))}, indent=1, ensure_ascii=False))
    print(len(todo), "asked,", len(answers), "kept")


if __name__ == "__main__":
    main(sys.argv[1:] or ["demo.json", "dev.json", "held_out.json"])
