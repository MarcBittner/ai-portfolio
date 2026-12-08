"""Print the gateway requests the guided path makes, as prewarm.jsonl lines (llm-gateway/prewarm.jsonl)."""

import json

from . import llm
from .analyze import analyze
from .data import bundle


def lines() -> list[dict]:
    res = analyze(bundle(), {}, use_model=False)
    out = [(llm.SEM_SYSTEM, u, 6) for u in res["pending_semantics"].values()]
    out += [(llm.ASK_SYSTEM, llm.ask_prompt(q["stream"], q["kind"], q["detail"]), 50) for q in res["questions"][: res["ask_limit"]]]
    return [{"model": None, "messages": [{"role": "system", "content": s}, {"role": "user", "content": u}],
             "max_tokens": m, "temperature": 0} for s, u, m in out]


if __name__ == "__main__":
    for rec in lines():
        print(json.dumps(rec))
