"""Record a Claude model's answer for every prompt the app builds. Run once while building:

    PYTHONPATH=src python tools/record.py

Answers already stored under their prompt's hash are kept.
"""

import asyncio
import json
import sys
import tempfile
from pathlib import Path

from mcp import Client

from refundcheck import agents
from refundcheck.pipeline import QUESTIONS, run_answer
from refundcheck.server import build_server
from refundcheck.terms import WORDINGS

OUT = Path(__file__).parents[1] / "src/refundcheck/data/recorded.json"
COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
           "--no-session-persistence", "--output-format", "json",
           "--system-prompt", "You do exactly what the message asks and reply in the format it names."]


async def main(only: list[str]) -> None:
    stored = json.loads(OUT.read_text()) if OUT.exists() else {}
    pending: dict[str, asyncio.Task] = {}
    slots = asyncio.Semaphore(6)
    cwd = tempfile.mkdtemp()

    async def ask(text: str) -> dict:
        async with slots:
            for _ in range(3):
                proc = await asyncio.create_subprocess_exec(
                    *COMMAND, cwd=cwd, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
                out, _ = await asyncio.wait_for(proc.communicate(text.encode()), 180)
                try:
                    reply = json.loads(out)
                    body = reply["result"]
                    value = json.loads(body[body.index("{"): body.rindex("}") + 1])
                    return value
                except (ValueError, KeyError):
                    continue
        raise RuntimeError("No readable answer after three tries.")

    async def on_prompt(text: str, run: int) -> dict:
        key = agents.key(text, run)
        if key not in stored:
            if key not in pending:
                pending[key] = asyncio.create_task(ask(text))
            stored[key] = await pending[key]
            if len(stored) % 25 == 0:
                save()
                print(len(stored), flush=True)
        return stored[key]

    def save() -> None:
        OUT.write_text(json.dumps(dict(sorted(stored.items())), indent=0, ensure_ascii=False) + "\n")

    async with Client(build_server()) as client:
        jobs = [run_answer(client, q, w, r, on_prompt)
                for q in (only or QUESTIONS) for w in WORDINGS for r in (1, 2, 3)]
        try:
            await asyncio.gather(*jobs)
        finally:
            save()
    print("stored", len(stored))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
