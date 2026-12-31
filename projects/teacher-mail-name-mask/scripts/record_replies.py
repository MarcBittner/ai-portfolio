"""Record one model reply per sample. The prompt holds only the replaced text, and is saved."""

import json
import subprocess
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "mailmask" / "data"
sys.path.insert(0, str(DATA.parents[1]))

from mailmask.mask import check  # noqa: E402

COMMAND = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def main() -> None:
    instructions = (DATA / "prompts" / "instructions.txt").read_text(encoding="utf-8")
    for sample in json.loads((DATA / "samples.json").read_text(encoding="utf-8")):
        got = check(sample["text"], hide=sample["hide"])
        assert got.status == "ready", sample["id"]
        prompt = instructions + "\n" + got.masked + "\n"
        (DATA / "prompts" / f"{sample['id']}.txt").write_text(prompt, encoding="utf-8")
        reply = subprocess.run(COMMAND, input=prompt, capture_output=True, text=True, check=True).stdout
        (DATA / "replies" / f"{sample['id']}.txt").write_text(reply.strip() + "\n", encoding="utf-8")
        print(sample["id"], reply)


if __name__ == "__main__":
    main()
