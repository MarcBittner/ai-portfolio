"""Records a real model's answer for every prompt the app can send. Run once while building:
python tools/record.py. Needs the `claude` command line tool, signed in."""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from manualdesk import corpus, evaluate, model, service


def one(prompt):
    with tempfile.TemporaryDirectory() as empty:
        done = subprocess.run(
            ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
             "--system-prompt", model.SYSTEM, "--output-format", "json"],
            input=prompt, capture_output=True, text=True, timeout=180, cwd=empty, check=True)
    data = json.loads(done.stdout)
    usage = data["usage"]
    return model.key(prompt), {
        "prompt": prompt,
        "reply": data["result"],
        "input_tokens": usage["input_tokens"] + usage["cache_creation_input_tokens"]
        + usage["cache_read_input_tokens"],
        "output_tokens": usage["output_tokens"],
        "recorded_on": date.today().isoformat(),
    }


orders = [(o, c) for o in corpus.ORDERS for c in corpus.CHANGES]
orders += [(evaluate.order_for(q), "") for q in evaluate.QUESTIONS]
wanted = {p for o, c in orders if (p := service.prompt_for(o, c))}
saved = json.loads(model.RECORDED.read_text()) if model.RECORDED.exists() else {}
todo = sorted(p for p in wanted if model.key(p) not in saved)
print(len(wanted), "prompts,", len(todo), "to record")
with ThreadPoolExecutor(2) as pool:
    saved.update(pool.map(one, todo))
keep = {model.key(p) for p in wanted}
model.RECORDED.write_text(json.dumps({k: saved[k] for k in sorted(keep)}, indent=1) + "\n")
