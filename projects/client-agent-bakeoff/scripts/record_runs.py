"""Record one real run per vendor model: OpenRouter's free tier, or the Claude CLI for claude-* ids.

Usage: OPENROUTER_API_KEY=... python scripts/record_runs.py [model-id ...]
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from client_agent_bakeoff.agent import MODELS, SYSTEM, batch_prompt, parse  # noqa: E402
from client_agent_bakeoff.cases import test_set  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "src" / "client_agent_bakeoff" / "runs"
BATCH = 6


def call_claude(model: str, prompt: str) -> dict:
    cmd = ["claude", "-p", "--model", model, "--system-prompt", SYSTEM, "--tools", "", "--setting-sources", "", "--output-format", "json"]
    start = time.time()
    with tempfile.TemporaryDirectory() as empty:
        d = json.loads(subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=240, cwd=empty, check=True).stdout)
    u = d["usage"]
    return {
        "text": d["result"],
        "finish": d.get("stop_reason"),
        "usage": {
            "prompt_tokens": u["input_tokens"] + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0),
            "completion_tokens": u["output_tokens"],
        },
        "cost_usd": d["total_cost_usd"],
        "seconds": round(time.time() - start, 1),
    }


def call(model: str, prompt: str) -> dict:
    if model.startswith("claude-"):
        return call_claude(model, prompt)
    body = {
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        "max_tokens": 8000,
        "temperature": 0,
    }
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"authorization": f"Bearer {os.environ['OPENROUTER_API_KEY']}", "content-type": "application/json"},
    )
    start = time.time()
    with urllib.request.urlopen(req, timeout=240) as r:
        d = json.load(r)
    if "choices" not in d:
        raise RuntimeError(json.dumps(d)[:300])
    return {
        "text": d["choices"][0]["message"].get("content") or "",
        "finish": d["choices"][0].get("finish_reason"),
        "usage": d.get("usage", {}),
        "seconds": round(time.time() - start, 1),
    }


def main() -> None:
    OUT.mkdir(exist_ok=True)
    cases = test_set()
    wanted = sys.argv[1:] or [m["model"] for m in MODELS]
    for m in MODELS:
        if m["model"] not in wanted:
            continue
        path = OUT / f"{m['id']}.json"
        batches = json.loads(path.read_text())["batches"] if path.exists() else []
        for i in range(len(batches) * BATCH, len(cases), BATCH):
            chunk = cases[i : i + BATCH]
            try:
                res = call(m["model"], batch_prompt(chunk))
            except urllib.error.HTTPError as e:
                print(m["id"], "HTTP", e.code, e.read()[:300])
                break
            except Exception as e:  # noqa: BLE001
                print(m["id"], "error", e)
                break
            res["case_ids"] = [c.id for c in chunk]
            batches.append(res)
            path.write_text(json.dumps({"model": m["model"], "recorded": time.strftime("%Y-%m-%d"), "batches": batches}, indent=1))
            print(m["id"], i, res["seconds"], res["finish"], len(parse(res["text"])), res["usage"].get("completion_tokens"))


if __name__ == "__main__":
    main()
