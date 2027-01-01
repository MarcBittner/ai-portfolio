"""`python -m helpercheck new.json` with {"sentence": "..."}: prints the result as JSON, ends 0 only when released.

A sentence with recorded answers uses them. A new one is asked at LLM_GATEWAY_URL; without it, it is not tested.
"""
import json
import os
import sys
import urllib.request

from . import company, run

LONGEST = 300


def gateway(text: str) -> str:
    body = json.loads(text)
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": body["system"]},
                                      {"role": "user", "content": body["user"]}], "max_tokens": 300}).encode(),
        headers={"content-type": "application/json", "user-agent": "helpercheck"})
    with urllib.request.urlopen(req, timeout=60) as reply:
        out = json.load(reply)
    if out.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return out["choices"][0]["message"]["content"]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        with open(argv[0], encoding="utf-8") as handle:
            sentence = json.load(handle)["sentence"]
        if not isinstance(sentence, str) or not 0 < len(sentence.strip()) <= LONGEST:
            raise ValueError(f"the sentence must be 1 to {LONGEST} characters")
    except (IndexError, OSError, ValueError, KeyError, TypeError) as problem:
        print(json.dumps({"status": "not_tested", "message": f"usage: python -m helpercheck new.json ({problem})"}))
        return 1
    result = run.check(company.load(), sentence.strip(), live=gateway if os.environ.get("LLM_GATEWAY_URL") else None)
    judged = result.pop("judged", None)
    if judged:
        result["questions"] = {q: {side: sum(v.right for v in judged[side][q]) for side in ("before", "now")}
                               for q in judged["now"]}
    print(json.dumps(result, indent=1, ensure_ascii=False))
    return 0 if result["status"] == "released" else 1


if __name__ == "__main__":
    sys.exit(main())
