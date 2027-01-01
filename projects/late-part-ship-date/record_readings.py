"""Asks a Claude model to read each saved message, one at a time, and records its answers as they come.

Needs the `claude` command line tool. Run from the project folder: python record_readings.py
"""

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

DATA = Path(__file__).parent / "src" / "lateship" / "data"
COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
           "--output-format", "json"]

recorded = {}
with tempfile.TemporaryDirectory() as empty:
    for path in sorted((DATA / "texts").glob("*.txt")):
        asked = (DATA / "prompt.txt").read_text() + path.read_text()
        run = subprocess.run(COMMAND, input=asked, capture_output=True, text=True, timeout=120, check=True, cwd=empty)
        reply = json.loads(run.stdout)
        recorded[path.stem] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                               "model": next(iter(reply["modelUsage"])), "answer": json.loads(reply["result"])}
(DATA / "readings.json").write_text(json.dumps(recorded, indent=1) + "\n")
