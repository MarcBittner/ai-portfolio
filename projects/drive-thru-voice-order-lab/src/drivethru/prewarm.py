"""Print the gateway requests the guided model path makes, as prewarm.jsonl lines (llm-gateway/prewarm.jsonl)."""

import json

from . import llm
from .agent import redact
from .data import EVAL, SCRIPT

EXTRA = ["What's good for dessert?", "Actually take off the shake."]


def lines() -> list[dict]:
    texts = [redact(s["text"])[0] for s in SCRIPT] + [e[1] for e in EVAL] + EXTRA
    seen, out = set(), []
    for t in texts:
        if t in seen:
            continue
        seen.add(t)
        out.append({"model": None, "messages": [{"role": "system", "content": llm.SYSTEM}, {"role": "user", "content": t[:300]}],
                    "max_tokens": 6, "temperature": 0})
    return out


if __name__ == "__main__":
    for rec in lines():
        print(json.dumps(rec))
