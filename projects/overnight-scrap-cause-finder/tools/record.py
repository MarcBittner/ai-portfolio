"""Build step, run once: ask a Claude model about each case. It sees one prompt each, never a label.

Usage: python tools/record.py [name ...]   (needs the `claude` command line tool, signed in)
"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from scrapcause import model, plant  # noqa: E402
from scrapcause.gather import gather  # noqa: E402
from scrapcause.service import Service  # noqa: E402

OUT = plant.DATA / "recorded_answers.json"
work = tempfile.mkdtemp()
service = Service(Path(work))
asks = {c["id"]: (c["id"], plant.unreachable(c)) for c in plant.cases()}
asks |= {f"C01 without {m}": ("C01", m) for m in ("log", "order", "procedure")}


def ask(name):
    user = model.prompt(gather(service.db, *asks[name]))
    run = subprocess.run(
        ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
         "--system-prompt", model.SYSTEM, "--output-format", "json"],
        input=user, capture_output=True, text=True, timeout=180, cwd=work, check=True)
    reply = json.loads(run.stdout)
    use = reply["usage"]
    return name, {"prompt_sha": model.digest(user), "model": ", ".join(reply["modelUsage"]),
                  "tokens_in": use["input_tokens"] + use["cache_creation_input_tokens"] + use["cache_read_input_tokens"],
                  "tokens_out": use["output_tokens"], "date": date.today().isoformat(), "prompt": user,
                  "reply": reply["result"]}


with ThreadPoolExecutor(2) as pool:
    done = dict(pool.map(ask, sys.argv[1:] or asks))
old = json.loads(OUT.read_text())["answers"] if OUT.exists() and sys.argv[1:] else {}
OUT.write_text(json.dumps({"system": model.SYSTEM, "answers": old | done}, indent=1, ensure_ascii=False))
print(len(done), "recorded")
