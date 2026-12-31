"""Records the agent's five comments once. The page shows them as recorded; nothing calls a model at run time."""
import datetime
import json
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import check

PROMPT = (ROOT / "scripts/agent_prompt.txt").read_text()
MARK = {"add": "+", "del": "-", "same": " ", "skip": "@@"}


def main():
    base = check.lines(check.TF / "base/main.tf")
    out = {"model": None, "made": datetime.date.today().isoformat(), "comments": {}}
    for pr, meta in check.PRS.items():
        rows = check.diff(base, check.lines(check.source(pr, False)))
        text = PROMPT.format(title=meta["label"], diff="\n".join(MARK[r["kind"]] + r["text"] for r in rows))
        with tempfile.TemporaryDirectory() as cwd:
            raw = subprocess.run(
                ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
                 "--tools", "", "--output-format", "json"],
                input=text, cwd=cwd, check=True, capture_output=True, text=True, timeout=300,
            ).stdout
        reply = json.loads(raw)
        out["model"] = max(reply["modelUsage"], key=lambda m: reply["modelUsage"][m]["outputTokens"])
        out["comments"][pr] = reply["result"].strip()
        print(pr, "->", out["comments"][pr], "\n")
    (ROOT / "app/data/agent.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
