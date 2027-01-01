"""Records the readings: one fresh `claude -p` per paper, which sees the prompt, the paper and the schema only.

Run from the project folder: python tools/record.py <empty working directory>
Readings already on file are kept; a paper is read a second time only when the first reading fails the check.
"""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date

sys.path.insert(0, "src")

from paytrace import example, gen, reader  # noqa: E402
from paytrace.schemas import MODELS  # noqa: E402

SYSTEM = "You copy facts from one paper into fixed fields."


def call(kind, text, reason, where):
    cmd = ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--strict-mcp-config", "--tools", "",
           "--system-prompt", SYSTEM, "--output-format", "json",
           "--json-schema", json.dumps(MODELS[kind].model_json_schema())]
    for _ in range(3):
        done = subprocess.run(cmd, input=reader.prompt_for(kind, text, reason), capture_output=True, text=True,
                              cwd=where, timeout=180)
        try:
            out = json.loads(done.stdout)
            answer = out["structured_output"]
        except (json.JSONDecodeError, KeyError):
            continue
        return answer, out["duration_ms"] / 1000, next(iter(out["modelUsage"]))
    raise RuntimeError(f"no answer: {done.stdout[:300]} {done.stderr[:300]}")


def main(where):
    papers = [*example.papers(), example.paid_paper(), *(example.replacement(c) for c in example.CHOICES)]
    papers += [p for c in gen.cases() for p in c["papers"]]
    unique = {(p["kind"], p["text"]) for p in papers}
    path = reader.DATA / "readings.json"
    store = reader.STORE

    def one(item):
        kind, text = item

        def model(kind, text, attempt, reason):
            k = reader.key(kind, text, attempt)
            if k not in store["readings"]:
                answer, seconds, name = call(kind, text, reason, where)
                store["readings"][k] = {"answer": answer, "seconds": round(seconds, 2)}
                store["model"] = name
                store.setdefault("date", date.today().isoformat())
            return store["readings"][k]["answer"], store["readings"][k]["seconds"]

        return reader.read(kind, text, model)

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(one, sorted(unique)))
    path.write_text(json.dumps(store, sort_keys=True, separators=(",", ":")))
    print(len(unique), "papers;", sum(r.attempts > 1 for r in results), "read twice;",
          sum(r.fields is None for r in results), "for a person")
    for (kind, text), r in zip(sorted(unique), results):
        if r.attempts > 1:
            print("--", kind, r.attempts, r.fields is None, r.reason)


if __name__ == "__main__":
    main(sys.argv[1])
