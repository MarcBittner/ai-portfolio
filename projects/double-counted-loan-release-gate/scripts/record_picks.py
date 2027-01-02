"""Asks a Claude model once for each test question. The prompt holds the question and the tool list alone."""

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PICKS = ROOT / "src" / "loangate" / "picks"


def ask(question: dict) -> tuple[str, dict, str]:
    catalog = (ROOT / "src" / "loangate" / "catalog.json").read_text()
    prompt = (PICKS / "prompt.txt").read_text().replace("{catalog}", catalog).replace("{question}", question["text"])
    command = ["claude", "-p", prompt, "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
               "--tools", "", "--json-schema", (PICKS / "schema.json").read_text(), "--output-format", "json"]
    out = subprocess.run(command, capture_output=True, text=True, timeout=200, check=True, cwd="/tmp",
                         stdin=subprocess.DEVNULL)
    reply = json.loads(out.stdout)
    return question["id"], reply["structured_output"], next(iter(reply["modelUsage"]))


if __name__ == "__main__":
    questions = yaml.safe_load((ROOT / "golden" / "questions.yaml").read_text())
    with ThreadPoolExecutor(6) as pool:
        replies = list(pool.map(ask, questions))
    models = sorted({model for _, _, model in replies})
    lines = [f"    {json.dumps(key)}: {json.dumps(pick)}" for key, pick, _ in replies]
    text = '{\n  "models": %s,\n  "picks": {\n%s\n  }\n}\n' % (json.dumps(models), ",\n".join(lines))
    (PICKS / "picks.json").write_text(text)
