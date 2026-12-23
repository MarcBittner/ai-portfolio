"""Drafting. A language model writes when one is reachable; otherwise the passages are quoted."""
import json
import os
import re
import urllib.request

SYSTEM = ("You are a legal research assistant. Answer using only the numbered sources. Write at most three short "
          "sentences. Keep the words and figures of the source, including 'must', 'may' and 'not'. End every "
          "sentence with its source number in square brackets, for example [1]. If the sources do not answer, say so.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 250}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "caselaw-citation-check"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def quoted(hits: list[dict]) -> str:
    return "\n".join(f"{h['text']} {{{h['id']}}}" for h in hits[:2])


def draft(question: str, hits: list[dict], visitor: str = "", chat=gateway) -> dict:
    if not hits:
        return {"text": "", "source": "No passage found for this question"}
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        prompt = "\n".join(f"[{n}] ({h['jurisdiction']}, {h['title']}) {h['text']}" for n, h in enumerate(hits, 1))
        try:
            text, label = chat(SYSTEM, f"{prompt}\n\nQuestion: {question}", visitor)

            def cite(m: re.Match) -> str:
                n = int(m.group(1))
                return f"{{{hits[n - 1]['id']}}}" if 0 < n <= len(hits) else f"{{source {n}}}"

            # "[1]" only: paragraph pinpoints inside citations follow a space and a year or court code
            return {"text": re.sub(r"\[(\d)\]", cite, text), "source": label}
        except (OSError, RuntimeError, KeyError, ValueError):
            pass
    return {"text": quoted(hits), "source": "Quoted from the sources (no model reachable)"}
