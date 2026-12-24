"""Records one real model answer per case, retrieval mode and prompt version: python -m insightdesk.record"""
import json
import time
from pathlib import Path

from .data import CASES
from .llm import gateway, messages
from .retrieval import search

OUT = Path(__file__).with_name("recordings.json")


def key(case_id: str, mode: str, prompt: str) -> str:
    return f"{case_id}|{mode}|{prompt}"


def main() -> None:
    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    for case in CASES:
        for mode in ("keyword", "hybrid"):
            for prompt in ("v1", "v2", "v3"):
                k = key(case["id"], mode, prompt)
                if k in done:
                    continue
                msgs = messages(prompt, case["question"], search(case["question"], mode))
                start = time.perf_counter()
                try:
                    got = gateway(msgs, visitor=f"record-{k}", timeout=120)
                except RuntimeError as e:
                    print(k, e)
                    time.sleep(15)
                    continue
                done[k] = {"text": got["text"], "model": got["label"], "ms": round((time.perf_counter() - start) * 1000)}
                OUT.write_text(json.dumps(done, indent=1, sort_keys=True))
                print(k, done[k]["ms"], done[k]["text"][:200])
    print(len(done), "recorded")


if __name__ == "__main__":
    main()
