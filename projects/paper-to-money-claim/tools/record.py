"""Makes one recorded answer per folder with the Claude CLI and saves the prompt beside it.

Nothing else of the machine is sent: no settings, no tools, only the system line and the pages.
"""

import json
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from claimtrace.extract import RECORDED, SYSTEM, build_prompt  # noqa: E402
from claimtrace.pages import read_pdf  # noqa: E402
from tools.make_cases import OUT  # noqa: E402


def ask(kind: str, pages) -> dict:
    prompt = build_prompt(kind, pages)
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
             "--system-prompt", SYSTEM, "--output-format", "json"],
            input=prompt, capture_output=True, text=True, timeout=180, cwd=empty, check=True)
    reply = json.loads(done.stdout)
    usage = reply["usage"]
    tokens_in = sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return {"recorded_on": date.today().isoformat(), "system": SYSTEM, "prompt": prompt, "answer": reply["result"],
            "input_tokens": tokens_in, "output_tokens": usage["output_tokens"],
            "seconds": round(reply["duration_api_ms"] / 1000, 1)}


def main() -> None:
    RECORDED.mkdir(parents=True, exist_ok=True)
    for case in json.loads((OUT / "index.json").read_text()):
        pages = [p for paper in case["papers"] for p in read_pdf((OUT / case["id"] / paper["file"]).read_bytes())]
        record = ask(case["kind"], pages)
        (RECORDED / f"{case['id']}.json").write_text(json.dumps(record, indent=1) + "\n")
        print(case["id"], record["input_tokens"], record["output_tokens"], record["answer"][:80])


if __name__ == "__main__":
    main()
