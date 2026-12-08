"""Print the gateway requests behind the guided path as JSONL for projects/llm-gateway/prewarm.jsonl."""

import json
import os

from vsbench import agent, corpus, llm

os.environ.setdefault("LLM_GATEWAY_URL", "http://recorder")


def main() -> None:
    seen: list[dict] = []

    def record(system, prompt, visitor="", max_tokens=120):
        seen.append({"messages": [{"role": "system", "content": system},
                                  {"role": "user", "content": prompt}],
                     "model": None, "max_tokens": max_tokens})
        return None

    llm.chat = record
    for pid in corpus.sample_ids():
        agent.recommend(corpus.sample(pid), use_model=True)
    for line in seen:
        print(json.dumps(line))


if __name__ == "__main__":
    main()
