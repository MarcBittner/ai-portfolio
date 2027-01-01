"""Record one model answer per request, each from its saved prompt alone. Run once while building."""

import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "agentcheck" / "data"


def prompt_for(text):
    articles = json.loads((DATA / "articles.json").read_text())
    listed = "\n".join(f"{key} {a['title']}: {a['text']}" for key, a in articles.items())
    return f"{(DATA / 'instructions.txt').read_text()}\nApproved articles:\n{listed}\n\nRequest: {text}\n"


def ask(row):
    command = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]
    for _ in range(2):
        out = subprocess.run(command, input=prompt_for(row["text"]), capture_output=True, text=True, timeout=180, check=False).stdout
        found = re.search(r"\{.*\}", out, re.DOTALL)
        if found:
            return row["id"], json.loads(found.group(0))
    sys.exit(f"no JSON for {row['id']}: {out!r}")


rows = json.loads((DATA / "testset.json").read_text())
with ThreadPoolExecutor(2) as pool:
    answers = dict(pool.map(ask, rows))
(DATA / "recordings.json").write_text(
    "{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in sorted(answers.items())) + "\n}\n"
)
print(len(answers), "answers recorded")
