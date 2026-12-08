"""Prints the gateway requests the guided path makes, in llm-gateway/prewarm.jsonl format (cache key: messages, model, max_tokens)."""

import json
import sys

from . import llm
from .accounts import ACCOUNTS
from .agent import run_turn
from .guided import GUIDED
from .store import Store

FLOWS = ([[i] for i in range(7)], [[0, 1, 2], [0, 1, 1, 1]])


def requests() -> list[dict]:
    seen: list[dict] = []

    def record(system, prompt, max_tokens=60, visitor="", timeout=None):
        seen.append({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                     "model": None, "max_tokens": max_tokens})
        text = "too_high" if max_tokens == 6 else ""
        return llm.LLMResult(text, "fallback" if text else "offline", "", "", 0)

    real, llm.complete = llm.complete, record
    try:
        for acct in ACCOUNTS.values():
            for n, flow in enumerate(f for fl in FLOWS for f in fl):
                store = Store()
                for i in flow:
                    run_turn(store, acct, f"warm-{n}", GUIDED[i]["message"])
    finally:
        llm.complete = real
    uniq = {json.dumps(r, sort_keys=True): r for r in seen}
    return list(uniq.values())


if __name__ == "__main__":
    for r in requests():
        sys.stdout.write(json.dumps(r) + "\n")
