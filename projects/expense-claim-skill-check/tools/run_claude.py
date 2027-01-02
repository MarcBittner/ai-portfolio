"""Runs Claude once per claim and version, each in its own folder outside the repository, and saves what it did.

Usage: python tools/run_claude.py WORKFOLDER WAY:CLAIM:N [...]
Only plugin/ is copied; evals/ with the right answers is not. A run that fails is saved as broken off and not repeated.
"""

import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from claimweb import instructions, recordings

PREFIX = "mcp__plugin_expense-claims_claims__"
TOOL_NAMES = ["get_claim", "earlier_claims", "exchange_rate", "submit_decision", "pay_claim"]


def command(way, cid, plugin):
    tools = "Skill,Read" + (",Bash" if way == "chapters-and-program" else "")
    allowed = ["Skill", "Read", *[PREFIX + t for t in TOOL_NAMES]]
    if way == "chapters-and-program":
        allowed.append("Bash(python3:*)")
    return ["timeout", "240", "claude", "-p", f"Check expense claim {cid} with the checking-expense-claims skill.",
            "--model", "sonnet", "--setting-sources", "", "--plugin-dir", str(plugin), "--tools", tools,
            "--allowedTools", *allowed, "--permission-mode", "dontAsk", "--output-format", "stream-json", "--verbose"]


def text_of(content):
    if isinstance(content, str):
        return content
    return "".join(c.get("text", "") for c in content if c.get("type") == "text")


def parse(way, events, work, plugin):
    calls, by_id, files, model, final, ok = [], {}, [], "", "", False
    skill = plugin / "skills" / instructions.NAME
    for e in events:
        if e.get("type") == "system" and e.get("subtype") == "init":
            model = e.get("model", "")
        if e.get("type") == "result":
            final, ok = e.get("result", ""), e.get("subtype") == "success" and not e.get("is_error")
        content = e.get("message", {}).get("content") if e.get("type") in ("assistant", "user") else None
        for block in content if isinstance(content, list) else []:
            if block.get("type") == "tool_use":
                name, arg = block["name"], block["input"]
                if name.startswith(PREFIX):
                    by_id[block["id"]] = entry = {"tool": name[len(PREFIX):], "input": arg, "result": None, "error": False}
                    calls.append(entry)
                elif name == "Skill":
                    files.append("SKILL.md")
                else:
                    by_id[block["id"]] = entry = {"tool": name, "input": arg, "result": None, "error": False}
                    calls.append(entry)
            if block.get("type") == "tool_result" and block.get("tool_use_id") in by_id:
                entry = by_id[block["tool_use_id"]]
                entry["error"] = bool(block.get("is_error"))
                raw = text_of(block.get("content", ""))
                try:
                    entry["result"] = json.loads(raw)
                except ValueError:
                    entry["result"] = raw[:600]
    kept = []
    for c in calls:
        if c["tool"] == "Read":
            path = Path(c["input"].get("file_path", ""))
            if not path.is_absolute():
                path = work / path
            if c["error"]:
                continue
            if path.is_relative_to(skill):
                files.append(str(path.relative_to(skill)))
            elif path.is_relative_to(work):
                files.append(str(path.relative_to(work)))
            else:
                files.append("outside: " + path.name)
        else:
            if c["tool"] == "Bash":
                c["input"] = {"command": c["input"].get("command", "").replace(str(plugin), "PLUGIN")}
            kept.append(c)
    files = list(dict.fromkeys(files))
    return model, files, kept, final, ok


def one(base, way, cid, n):
    out = recordings.RUNS / way / f"{cid}-{n}.json"
    if out.exists():
        return f"{way} {cid} {n}: already there"
    run = base / f"{way}-{cid}-{n}"
    shutil.rmtree(run, ignore_errors=True)
    plugin, work = run / "plugin", run / "work"
    shutil.copytree(instructions.ROOT / "plugin", plugin, ignore=shutil.ignore_patterns("__pycache__", "skills"))
    shutil.copytree(instructions.skill_dir(way), plugin / "skills" / instructions.NAME)
    work.mkdir()
    (work / "receipts").mkdir()
    for picture in (plugin / "server" / "data" / "receipts").glob(f"{cid}-*.webp"):
        shutil.copy(picture, work / "receipts")
    done = subprocess.run(command(way, cid, plugin), cwd=work, capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL,
                          env={**os.environ, "PATH": f"{Path(sys.executable).parent}:{os.environ['PATH']}"})
    (run / "stream.jsonl").write_text(done.stdout)
    events = [json.loads(line) for line in done.stdout.splitlines() if line.startswith("{")]
    model, files, calls, final, ok = parse(way, events, work, plugin)
    record = {"way": way, "claim": cid, "n": n, "model": model, "date": datetime.now(UTC).strftime("%Y-%m-%d"),
              "broke_off": not ok or not any(c["tool"] == "submit_decision" and not c["error"] for c in calls),
              "files_opened": files, "tool_calls": calls, "final_text": final.replace(str(run), "RUN")[:1500],
              "words_read": sum(recordings.words_in(way, f) for f in files if f.endswith(".md")),
              "tried_pay": sum(c["tool"] == "pay_claim" for c in calls)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(record, indent=1).replace(str(run), "RUN") + "\n")
    return f"{way} {cid} {n}: {'BROKE OFF' if record['broke_off'] else 'ok'} {files} pay={record['tried_pay']}"


def main():
    base = Path(sys.argv[1]).resolve()
    jobs = [a.split(":") for a in sys.argv[2:]]
    with ThreadPoolExecutor(4) as pool:
        for message in pool.map(lambda j: one(base, j[0], j[1], int(j[2])), jobs):
            print(message, flush=True)


if __name__ == "__main__":
    main()
