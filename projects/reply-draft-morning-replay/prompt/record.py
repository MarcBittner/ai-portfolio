"""Records one draft per message with `claude -p`. Reads the message and the pages, never the right answers.

Usage: DRAFT_MODEL=... python prompt/record.py messages.json drafts.json
"""

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "src" / "draftmorning" / "data"


def page_text(book):
    out = []
    for p in book["pages"]:
        until = p["until"] or "still valid"
        head = f"## {book['shops'][p['shop']]} ({p['shop']}): {p['title']} ({p['topic']}), from {p['from']} to {until}"
        out.append(head + "\n" + " ".join(p["sentences"]))
    return "\n\n".join(out)


def prompt_for(message, book):
    return (HERE / "prompt.md").read_text().format(
        today=book["today"], pages=page_text(book), shop=book["shops"][message["shop"]],
        picture="yes" if message["picture"] else "no", text=message["text"],
        orders=json.dumps(message["orders"], indent=1), form=(HERE / "form.json").read_text())


def record(message, book, empty):
    command = ["claude", "-p", "--model", os.environ["DRAFT_MODEL"], "--setting-sources", "",
               "--strict-mcp-config", "--tools", ""]
    for _ in range(3):
        run = subprocess.run(command, input=prompt_for(message, book), capture_output=True, text=True,
                             timeout=120, cwd=empty)
        try:
            return json.loads(run.stdout[run.stdout.index("{"): run.stdout.rindex("}") + 1])
        except ValueError:
            continue
    raise RuntimeError(f"no draft for {message['id']}: {run.stdout[:200]}")


def main(source, target):
    book = json.loads((DATA / "pages.json").read_text())
    messages = json.loads((DATA / source).read_text())
    with tempfile.TemporaryDirectory() as empty, ThreadPoolExecutor(6) as pool:
        drafts = list(pool.map(lambda m: record(m, book, empty), messages))
    (DATA / target).write_text(json.dumps({m["id"]: d for m, d in zip(messages, drafts)}, indent=1))
    print(target, len(drafts))


if __name__ == "__main__":
    main(*sys.argv[1:])
