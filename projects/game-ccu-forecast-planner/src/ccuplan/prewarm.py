"""Prints the guided model requests as gateway prewarm lines: python -m ccuplan.prewarm >> projects/llm-gateway/prewarm.jsonl"""
import json

from ccuplan import events
from ccuplan.samples import SAMPLES

if __name__ == "__main__":
    for s in SAMPLES:
        if not events.INJECTION.search(s["text"]):
            print(json.dumps({"messages": [{"role": "system", "content": events.SYSTEM}, {"role": "user", "content": s["text"]}],
                              "model": None, "max_tokens": 90}))
