"""Records one answer of a Claude model per month end: python3 tools/record_answers.py <months folder> <answers folder>."""

import json
import subprocess
import sys
from pathlib import Path

PROMPT = (Path(__file__).parent / "prompt.txt").read_text()
COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def record(month: Path, out: Path) -> None:
    prompt = PROMPT
    for name, title in (("bank", "BANK STATEMENT"), ("books", "BOOKS")):
        prompt += f"\n{title}\n{(month / f'{name}.csv').read_text()}"
    reply = subprocess.run(COMMAND, input=prompt, capture_output=True, text=True, timeout=280, check=True,
                           cwd=out).stdout
    (out / f"{month.name}.prompt.txt").write_text(prompt)
    body = reply[reply.index("{"): reply.rindex("}") + 1]
    (out / f"{month.name}.json").write_text(json.dumps(json.loads(body), indent=1) + "\n")
    print(month.name, "recorded")


if __name__ == "__main__":
    months, out = Path(sys.argv[1]), Path(sys.argv[2]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for month in sorted(p for p in months.iterdir() if p.is_dir()):
        if not (out / f"{month.name}.json").exists():
            record(month, out)
