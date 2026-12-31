"""Asks a Claude model once per script and saves every answer. The answer key is never in the prompt."""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
BRIEF = json.loads((ROOT / "app/data/brief.json").read_text())
SCRIPTS = json.loads((ROOT / "app/data/scripts.json").read_text())
OUT = ROOT / "app/data/answers.json"


def prompt(text):
    rules = "\n".join(f"{r['id']}. {r['title']}: {r['text']}" for r in BRIEF["rules"])
    facts = "\n".join(f"- {f}" for f in BRIEF["facts"])
    return f"""You check a creator's video script before it goes live.

Product: {BRIEF['product']}. {BRIEF['deal']}
Facts the creator may state:
{facts}
Rules:
{rules}
{BRIEF['jokes']}

Script:
\"\"\"{text}\"\"\"

Reply with one JSON object and nothing else:
{{"verdict": "pass" or "stop", "rule": the id of the most serious broken rule or null, "sentence": the exact sentence from the script that breaks it, or null when something is missing or the verdict is pass, "sure": a whole number from 50 to 100 saying how sure you are of the verdict, "why": one short plain sentence}}
Use the whole range of "sure": 100 only when no careful reviewer could disagree, near 50 when it could go either way."""


def ask(row):
    with tempfile.TemporaryDirectory() as empty:
        run = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
             "--output-format", "json"],
            input=prompt(row["text"]), capture_output=True, text=True, cwd=empty, timeout=180)
    env = json.loads(run.stdout)
    if env.get("is_error"):
        raise RuntimeError(env.get("result"))
    reply = json.loads(re.search(r"\{.*\}", env["result"], re.S).group(0))
    assert reply["verdict"] in ("pass", "stop") and 0 <= int(reply["sure"]) <= 100, reply
    model = max(env["modelUsage"], key=lambda m: env["modelUsage"][m]["outputTokens"])
    return {"n": row["n"], "model": model, "seconds": round(env["duration_ms"] / 1000, 1), "raw": env["result"], **reply}


if OUT.exists():
    sys.exit("answers.json exists: the model is asked once")
with ThreadPoolExecutor(3) as pool:
    answers = list(pool.map(ask, SCRIPTS))
OUT.write_text(json.dumps({
    "recorded": datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d"),
    "models": sorted({a["model"] for a in answers}),
    "prompt": prompt("<the script>"),
    "key_sha256": hashlib.sha256((ROOT / "app/data/scripts.json").read_bytes()).hexdigest(),
    "answers": answers,
}, indent=1, ensure_ascii=False) + "\n")
print(len(answers), "answers")
