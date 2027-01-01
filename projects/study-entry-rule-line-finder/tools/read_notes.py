"""Asks a Claude model to read each note once and saves the answers to data/note_readings.json."""
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "src" / "linefinder" / "data"


def key(date, text):
    return hashlib.sha256(f"{date}\n{text}".encode()).hexdigest()[:16]


def ask(note):
    date, text = note
    prompt = (DATA / "note_prompt.txt").read_text().replace("{date}", date).replace("{text}", text)
    out = subprocess.run(["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
                          "--tools", ""], input=prompt, capture_output=True, text=True, timeout=180, check=True,
                         cwd="/").stdout.strip()
    out = out.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return key(date, text), json.loads(out)


records = json.loads((DATA / "records.json").read_text())
notes = sorted({(x["date"], x["text"]) for r in records for x in r["lines"] if x["kind"] == "Note"})
with ThreadPoolExecutor(2) as pool:
    answers = dict(pool.map(ask, notes))
(DATA / "note_readings.json").write_text(json.dumps(answers, indent=1, sort_keys=True) + "\n")
print(len(answers), "notes read")
