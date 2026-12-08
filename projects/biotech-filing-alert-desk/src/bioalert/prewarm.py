"""Print the gateway requests the guided path makes, as prewarm.jsonl lines (llm-gateway/prewarm.jsonl)."""

import json

from . import llm, store


def lines() -> list[dict]:
    out = []
    for rec in store.RECORDS.values():
        if rec["duplicate_of"]:
            continue
        out.append((llm.NOTE_SYSTEM, rec["text"][:900], 60))
        if rec["event"] == "other":
            out.append((llm.TYPE_SYSTEM, rec["text"][:700], 6))
    return [{"model": None, "messages": [{"role": "system", "content": s}, {"role": "user", "content": u}],
             "max_tokens": m, "temperature": 0} for s, u, m in out]


if __name__ == "__main__":
    for rec in lines():
        print(json.dumps(rec))
