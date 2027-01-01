"""Records one answer set per combination of fixes: saves the prompt, asks the model once, saves what it said.

Run from the project folder: python record/record.py [key ...]
"""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from answercheck import agent  # noqa: E402

DATA = ROOT / "src" / "answercheck" / "data"
CMD = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def prompt(fixes):
    docs = [d for d in json.loads((DATA / "archive.json").read_text()) if d["folder"] in agent.folders(fixes)]
    questions = json.loads((DATA / "questions.json").read_text())
    sources = "\n\n".join(f"[{d['id']}] {d['title']} ({d['kind']}, {d['date']})\n{d['text']}" for d in docs)
    asked = "\n".join(f"{q['n']}. {q['question']}" for q in questions)
    return (
        "You are playing an agent. Follow its instructions exactly, and answer each question on its own.\n\n"
        f"AGENT INSTRUCTIONS\n{agent.instructions(fixes)}\n\nSOURCES\n{sources}\n\nQUESTIONS\n{asked}\n\n"
        "HOW TO REPLY\nReply with JSON only, no other text: an array with one object per question, "
        '{"n": <question number>, "sentences": [{"text": "<one sentence of your answer>", '
        '"source": "<id of the source it comes from, or null>", '
        '"quote": "<the passage of that source, copied character for character, or null>"}]}\n'
    )


def main(keys):
    combos = agent.all_keys()
    for name in keys or combos:
        text = prompt(combos[name])
        (ROOT / "record" / "prompts" / f"{name}.txt").write_text(text)
        with tempfile.TemporaryDirectory() as empty:
            out = subprocess.run(CMD, input=text, capture_output=True, text=True, timeout=900, cwd=empty, check=True).stdout
        answers = json.loads(re.search(r"\[.*\]", out, re.S).group(0))
        assert [a["n"] for a in answers] == list(range(1, 61)), f"{name}: answers missing"
        (DATA / f"answers-{name}.json").write_text(json.dumps(answers, indent=1) + "\n")
        print(name, sum(len(a["sentences"]) for a in answers), "sentences", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
