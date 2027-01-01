"""Record Claude's runs: every question with and without the Skill. Nothing in a record is written by hand.

usage: python eval/record.py WORKDIR [QUESTION_ID ...]    (with the app running on PORT, default 8080, and `claude` signed in)
"""

import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from partdesk.questions import QUESTIONS  # noqa: E402

OUT = ROOT / "src" / "partdesk" / "recorded"
TOOLS = ["check_serial", "search_parts", "get_part", "get_stock"]


def command(work: Path, skill: bool) -> list[str]:
    allowed = [f"mcp__parts__{name}" for name in TOOLS]
    args = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config",
            "--mcp-config", str(work / "mcp.json"), "--output-format", "stream-json", "--verbose"]
    if skill:
        script = work / "plugin" / "skills" / "spare-parts-desk" / "scripts" / "pick_part.py"
        args += ["--plugin-dir", str(work / "plugin"), "--tools", "Skill,Bash"]
        allowed += ["Skill", f"Bash(python3 {script}:*)"]
    else:
        args += ["--tools", ""]
    return [*args, "--allowedTools", *allowed]


def parse(content):
    text = content if isinstance(content, str) else "".join(b.get("text", "") for b in content)
    try:
        return json.loads(text)
    except ValueError:
        return text


def record(work: Path, qid: str, skill: bool) -> str:
    question = QUESTIONS[qid]
    prompt = (ROOT / "src" / "partdesk" / "prompt.txt").read_text().replace("{question}", question.text)
    done = subprocess.run(command(work, skill), input=prompt, capture_output=True, text=True, cwd=work, timeout=300)
    events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    # Where the Skill was unpacked on the recording machine says nothing, so it is cut from commands.
    here = f"{work / 'plugin' / 'skills'}/"
    calls, waiting, result, model = [], {}, None, None
    for event in events:
        if event["type"] == "system" and event.get("subtype") == "init":
            model = event["model"]
        elif event["type"] == "result":
            result = event
        elif event["type"] in ("assistant", "user") and isinstance(event["message"]["content"], list):
            for block in event["message"]["content"]:
                if block["type"] == "tool_use":
                    name = block["name"].removeprefix("mcp__parts__")
                    arguments = block["input"]
                    if name == "Bash":
                        name, arguments = "Skill script", {"command": arguments["command"].replace(here, "")}
                    elif name == "Skill":
                        name = "Skill loaded"
                    waiting[block["id"]] = {"tool": name, "arguments": arguments}
                    calls.append(waiting[block["id"]])
                elif block["type"] == "tool_result":
                    call = waiting[block["tool_use_id"]]
                    call["result"] = parse(block.get("content", ""))
                    call["is_error"] = bool(block.get("is_error"))
    if not result or result.get("is_error"):
        return f"FAILED {qid} skill={skill}: {done.stderr[-500:]} {result}"
    usage = result["usage"]
    data = {
        "question_id": qid,
        "skill": skill,
        "model": model,
        "recorded_on": datetime.now(UTC).date().isoformat(),
        "prompt": prompt,
        "calls": calls,
        "answer": result["result"],
        "usage": {
            "input_tokens": usage["input_tokens"],
            "cache_creation_input_tokens": usage["cache_creation_input_tokens"],
            "cache_read_input_tokens": usage["cache_read_input_tokens"],
            "output_tokens": usage["output_tokens"],
            "cache_creation": usage["cache_creation"],
        },
        "requests": result["num_turns"],
        "duration_ms": result["duration_ms"],
        "denied": len(result.get("permission_denials", [])),
    }
    (OUT / f"{qid}-{'on' if skill else 'off'}.json").write_text(json.dumps(data, indent=1) + "\n")
    return f"ok {qid} skill={skill} calls={len(calls)} denied={data['denied']} {data['duration_ms']}ms"


def main() -> None:
    work = Path(sys.argv[1]).resolve()
    shutil.copytree(ROOT / "plugin", work / "plugin", dirs_exist_ok=True)
    url = f"http://127.0.0.1:{os.environ.get('PORT', '8080')}/mcp"
    (work / "mcp.json").write_text(json.dumps({"mcpServers": {"parts": {"type": "http", "url": url}}}))
    OUT.mkdir(exist_ok=True)
    jobs = [(qid, skill) for skill in (True, False) for qid in sys.argv[2:] or QUESTIONS]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for line in pool.map(lambda job: record(work, *job), jobs):
            print(line, flush=True)


if __name__ == "__main__":
    main()
