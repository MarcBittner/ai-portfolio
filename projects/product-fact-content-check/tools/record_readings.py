"""Records what a Claude model reads in each picture and text, once. Each call sees its prompt and one piece.

    python tools/record_readings.py        # needs the `claude` command
"""

import base64
import json
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "src" / "factcheck" / "data"
BASE = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", ""]


def ask(content: list) -> str:
    message = json.dumps({"type": "user", "message": {"role": "user", "content": content}})
    with tempfile.TemporaryDirectory() as empty:
        run = subprocess.run(
            [*BASE, "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"],
            input=message + "\n", capture_output=True, text=True, timeout=240, cwd=empty, check=True,
        )
    for line in run.stdout.splitlines():
        event = json.loads(line)
        if event.get("type") == "result":
            return event["result"]
    raise RuntimeError("no result")


def as_json(answer: str):
    start = min(i for i in (answer.find("{"), answer.find("[")) if i >= 0)
    end = max(answer.rfind("}"), answer.rfind("]"))
    return json.loads(answer[start : end + 1])


def read_piece(piece: dict):
    if piece["kind"] == "picture":
        data = base64.b64encode((DATA / "pictures" / piece["file"]).read_bytes()).decode()
        content = [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}},
            {"type": "text", "text": (HERE / "prompts" / "picture-reading.txt").read_text()},
        ]
    else:
        content = [{"type": "text", "text": (HERE / "prompts" / "text-reading.txt").read_text() + piece["text"]}]
    return piece["id"], as_json(ask(content))


def main() -> None:
    pieces = json.loads((DATA / "pieces.json").read_text())
    with ThreadPoolExecutor(6) as pool:
        readings = dict(pool.map(read_piece, pieces))
    (DATA / "readings.json").write_text(json.dumps(readings, indent=1, sort_keys=True) + "\n")
    print(len(readings), "readings")


if __name__ == "__main__":
    main()
