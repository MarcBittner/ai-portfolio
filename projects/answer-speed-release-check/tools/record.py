"""Makes the recordings once: every model call of every step, with its measured time and size.

Run from anywhere: python tools/record.py. Needs the `claude` command line. Calls already recorded are kept.
"""

import json
import os
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from speedcheck.filings import COMPANIES
from speedcheck.questions import QUESTIONS

OUT = ROOT / "src" / "speedcheck" / "data" / "recordings.json"
PROMPTS = {path.stem: path.read_text() for path in (ROOT / "prompts").glob("*.txt")}
GONE = "(the notes did not answer in time)"
lock = threading.Lock()
saved = json.loads(OUT.read_text()) if OUT.exists() else {"recorded": str(datetime.now(UTC).date()), "calls": {}}


def table(company):
    rows = COMPANIES[company]["rows"]
    return "name | 2024 | 2025\n" + "\n".join(f"{name} | {a} | {b}" for name, (a, b) in rows.items())


def ask(key, step, model, user):
    if key in saved["calls"]:
        return saved["calls"][key]["text"]
    command = ["claude", "-p", "--model", model, "--setting-sources", "", "--strict-mcp-config", "--tools", "", "--effort", "low",
               "--system-prompt", PROMPTS[step], "--output-format", "json"]
    env = os.environ | {"CLAUDE_CODE_DISABLE_THINKING": "1"}
    for attempt in range(3):
        with tempfile.TemporaryDirectory() as empty:
            done = subprocess.run(command, input=user, capture_output=True, text=True, cwd=empty, env=env,
                                  timeout=180, check=False)
        reply = json.loads(done.stdout or "{}")
        if reply.get("subtype") == "success" and not reply.get("is_error"):
            break
    else:
        raise SystemExit(f"{key}: {done.stdout[:500]} {done.stderr[:500]}")
    usage = reply["usage"]
    call = {
        "text": reply["result"].strip(),
        "first_s": round((reply["ttft_ms"] - reply["time_to_request_ms"]) / 1000, 3),
        "total_s": round(reply["duration_api_ms"] / 1000, 3),
        "tokens_in": usage["input_tokens"] + usage["cache_creation_input_tokens"] + usage["cache_read_input_tokens"],
        "tokens_out": usage["output_tokens"],
        "model": model,
    }
    call["first_s"] = min(call["first_s"], call["total_s"])
    with lock:
        saved["calls"][key] = call
        OUT.write_text(json.dumps(saved, indent=1, sort_keys=True) + "\n")
    return call["text"]


def record(question):
    name, notes = COMPANIES[question.company]["name"], COMPANIES[question.company]["notes"]
    head = f"Company: {name}\nQuestion: {question.text}\n\n"
    figures = table(question.company)
    key = question.id + "/"

    found = ask(key + "numbers", "numbers", "sonnet", head + "Figures:\n" + figures)
    notes_text = head + "Notes:\n" + "\n".join(notes)
    chain = ask(key + "notes_chain", "notes", "sonnet", notes_text + "\n\nFigures found by the step before:\n" + found)
    blind = ask(key + "notes_blind", "notes", "sonnet", notes_text)

    for variant, sentences, writer, suffix in (
        ("chain", chain, "sonnet", ""), ("blind", blind, "sonnet", ""), ("small", chain, "haiku", ""),
        ("gone", GONE, "sonnet", ""), ("small_gone", GONE, "haiku", ""),
    ):
        given = f"Figures:\n{found}\n\nNotes:\n{sentences}"
        draft = ask(f"{key}write_{variant}{suffix}", "write", writer, head + given)
        ask(f"{key}check_{variant}", "check", "sonnet",
            head + f"Figure table:\n{figures}\n\nNotes:\n{sentences}\n\nDraft answer:\n{draft}")
    print(question.id, len(saved["calls"]), flush=True)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(record, QUESTIONS))
