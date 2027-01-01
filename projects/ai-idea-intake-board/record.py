"""Run once while building: asks Claude to read each idea's words, saves prompt and answer.

Only new ideas are asked; pass any argument to ask all again.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parent / "src/ideaboard"
INSTRUCTION = (ROOT / "reading_instruction.txt").read_text()


def main() -> None:
    saved = ROOT / "recorded_readings.json"
    out = json.loads(saved.read_text()) if saved.exists() else {}
    for idea in json.loads((ROOT / "ideas.json").read_text()):
        if idea["id"] in out and (ROOT / "prompts" / f"{idea['id']}.txt").exists() and not sys.argv[1:]:
            continue
        prompt = f"{INSTRUCTION}\n<idea>\n{idea['text']}\n</idea>\n"
        (ROOT / "prompts" / f"{idea['id']}.txt").write_text(prompt)
        run = subprocess.run(["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
                              "--tools", "", "--output-format", "json"], input=prompt, capture_output=True, text=True,
                             timeout=180, check=True, cwd=tempfile.gettempdir())
        reply = json.loads(run.stdout)
        out[idea["id"]] = {"answer": reply["result"], "models": sorted(reply.get("modelUsage", {}))}
        print(idea["id"], reply["result"])
    saved.write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    main()
