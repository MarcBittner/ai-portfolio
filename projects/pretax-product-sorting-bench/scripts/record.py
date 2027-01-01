"""Records the model answers the page is built on. Needs the `claude` command line tool, signed in.

One fresh call for each product and way, with the saved prompt and nothing else. A line already in
data/answers.jsonl is never asked again and never edited.
"""

import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from pretax_bench import prompts, rules

DATA = ROOT / "data"
OUT = DATA / "answers.jsonl"
MODELS = {"small": "haiku", "large": "sonnet"}
# call name -> (model size, prompt file, is rule text given)
CALLS = {
    "short": ("small", "short", False),
    "found": ("small", "found", True),
    "reworded": ("small", "found-reworded", True),
    "large": ("large", "found", True),
}
NEW_ANSWER = "faq-15"


def ask(model, system, message):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_SESSION_ID", "CLAUDE_EFFORT",
                                                          "CLAUDE_CODE_USER_EMAIL")}
    cmd = ["claude", "-p", "--model", model, "--effort", "low", "--setting-sources", "", "--strict-mcp-config",
           "--tools", "", "--safe-mode", "--no-session-persistence", "--system-prompt", system,
           "--output-format", "json"]
    with tempfile.TemporaryDirectory() as empty:
        run = subprocess.run(cmd, check=False, input=message, capture_output=True, text=True, env=env, cwd=empty, timeout=240)
    reply = json.loads(run.stdout)
    if reply.get("is_error"):
        raise RuntimeError(reply.get("result"))
    use = reply["usage"]
    total_in = sum(use.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return reply["result"], total_in, use["output_tokens"], next(iter(reply["modelUsage"]))


def jobs():
    passages = json.loads((DATA / "rules.json").read_text())["passages"]
    products = json.loads((DATA / "products.json").read_text())
    by_id = {p["id"]: p for p in passages}
    full = rules.Search(passages)
    before = rules.Search([p for p in passages if p["id"] != NEW_ANSWER])
    for corpus, search in (("full", full), ("before-q15", before)):
        for product in products:
            if corpus == "before-q15" and product["department"] != "wearable":
                continue
            found = search.top(" ".join((product["department"], product["name"], product["text"])))
            for call, (size, prompt, grounded) in CALLS.items():
                if corpus == "before-q15" and not grounded:
                    continue
                given = found if grounded else []
                yield {"call": call, "corpus": corpus, "product": product["id"], "model": MODELS[size],
                       "prompt": prompt, "given": given, "message": prompts.message(product, given, by_id)}


def main():
    done = set()
    if OUT.exists():
        done = {(r["call"], r["corpus"], r["product"]) for r in map(json.loads, OUT.read_text().splitlines())}
    todo = [j for j in jobs() if (j["call"], j["corpus"], j["product"]) not in done]
    system = {name: (ROOT / "prompts" / f"{name}.txt").read_text() for name in ("short", "found", "found-reworded")}

    # What the tool sends on its own, measured once for each model and left out of the counts.
    own_path = DATA / "tool_context.json"
    own = json.loads(own_path.read_text()) if own_path.exists() else {}
    for model in MODELS.values():
        if model not in own:
            own[model] = ask(model, ".", ".")[1]
    own_path.write_text(json.dumps(own) + "\n")

    def one(job):
        raw, total_in, out, served = ask(job["model"], system[job["prompt"]], job["message"])
        return {**job, "model": served, "raw": raw, "input_tokens": total_in - own[job["model"]], "output_tokens": out}

    failed = 0
    with ThreadPoolExecutor(4) as pool, OUT.open("a") as out:
        for future in [pool.submit(one, j) for j in todo]:
            try:
                out.write(json.dumps(future.result(), ensure_ascii=False) + "\n")
                out.flush()
            except (RuntimeError, ValueError, KeyError, subprocess.TimeoutExpired) as error:  # a failed call is asked again on the next run
                failed += 1
                print("failed:", str(error)[:200])
    print(f"asked {len(todo)}, failed {failed}")


if __name__ == "__main__":
    main()
