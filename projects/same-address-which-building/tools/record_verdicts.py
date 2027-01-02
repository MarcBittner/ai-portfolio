"""Ask a model for its verdicts, in lots, from the saved prompt and the pairs alone. The key is never sent.

    python tools/record_verdicts.py small|large

Runs `claude -p` with no tools, no settings and the saved prompt as the whole system prompt.
Every reply is kept as it came. A second run asks only for pairs that have no verdict yet.
"""

import json
import os
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from whichbuilding.gateway import MODELS, PROMPT, proof_key, replies  # noqa: E402
from whichbuilding.pairs import question_pairs, second_town  # noqa: E402

LOT = 30


def ask(model: str, lot: list) -> dict:
    text = "\n\n".join(f"PAIR {i}\n{t}" for i, t, _, _ in lot)
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(
            ["claude", "-p", "--model", model, "--system-prompt", PROMPT, "--setting-sources", "", "--strict-mcp-config",
             "--tools", "", "--output-format", "json"],
            input=text, capture_output=True, text=True, timeout=280, cwd=empty,
            env={**os.environ, "MAX_THINKING_TOKENS": "0"},
        )
    got = json.loads(done.stdout)
    return {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"), "models_reported": sorted(got["modelUsage"]),
        "thinking_tokens": got["usage"].get("output_tokens_details", {}).get("thinking_tokens"),
        "pair_ids": [i for i, *_ in lot], "reply": got["result"],
    }


def main(size: str) -> None:
    model = MODELS[size]
    path = Path(__file__).resolve().parents[1] / "src/whichbuilding/data" / f"verdicts-{size}.json"
    stored = json.loads(path.read_text()) if path.exists() else {}
    if stored.get("key") != proof_key(model["name"]):
        stored = {"model": model["name"], "key": proof_key(model["name"]), "lots": []}
    pairs = list(second_town()[0]) + question_pairs()
    random.Random(1).shuffle(pairs)
    have = replies(stored)
    todo = [p for p in pairs if p[0] not in have]
    with ThreadPoolExecutor(3) as pool:
        for lot in pool.map(lambda lot: ask(model["name"], lot), [todo[i:i + LOT] for i in range(0, len(todo), LOT)]):
            stored["lots"].append(lot)
            path.write_text(json.dumps(stored, indent=1) + "\n")
            print(size, len(replies(stored)), "of", len(pairs), "thinking", lot["thinking_tokens"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
