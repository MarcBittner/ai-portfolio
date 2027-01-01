"""Asks a Claude model once per conversation, each from its own saved prompt, and stores the replies as given."""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src/liveyes/data"
CMD = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def prompt(c: dict) -> str:
    typed = "\n".join(f"- {line}" for line in c["typed"])
    return (DATA / "reader_prompt.txt").read_text().replace("{ask}", c["ask"]).replace("{typed}", typed)


def ask(c: dict) -> tuple[str, str]:
    out = subprocess.run(CMD, input=prompt(c), capture_output=True, text=True, check=True, cwd="/tmp", timeout=300)
    return c["id"], out.stdout.strip()


if __name__ == "__main__":
    data = json.loads((DATA / "conversations.json").read_text())
    with ThreadPoolExecutor(2) as pool:
        answers = dict(pool.map(ask, data["requests"] + data["labelled"]))
    (DATA / "recorded_answers.json").write_text(json.dumps(answers, indent=1) + "\n")
