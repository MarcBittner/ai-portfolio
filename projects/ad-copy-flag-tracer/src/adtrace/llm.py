"""Translate a written rule into a logic path. Code checks the result before it can be used."""

import json
import os
import re
import urllib.error
import urllib.request

from .rules import apply_rule, logic, sentences

SYSTEM = ('Turn an advertising rule into JSON: {"when": [words that trigger the rule], '
          '"requires": [words the ad must also contain]}. Use only words from the rule. Reply with JSON only.')

_QUOTED = re.compile(r"[\"“]([^\"”]{2,40})[\"”]")
_MUST = re.compile(r"\b(?:must|has to|have to|needs? to|should)\b", re.I)


def _pattern(term: str) -> str:
    return r"\b" + re.escape(term.strip().lower()) + r"\b"


def offline(text: str) -> dict:
    m = _MUST.search(text)
    if not m:
        return {"error": "The offline reader needs a rule with 'must'. Try the model."}
    when = _QUOTED.findall(text[: m.start()])
    requires = _QUOTED.findall(text[m.end():])
    if not when:
        return {"error": "No quoted trigger words before 'must'. The offline reader only reads quoted terms; "
                         "try the model."}
    return {"when": when, "requires": requires}


def _call(text: str, visitor: str) -> dict:
    body = {"messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
            "max_tokens": 80, "temperature": 0}
    req = urllib.request.Request(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=85) as r:
        return json.loads(r.read())


def model(text: str, visitor: str = "") -> dict:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {"error": "No model gateway is configured here. Use the offline reader."}
    try:
        d = _call(text, visitor)
        raw = d["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        return {"error": "Daily model limit reached." if e.code == 429 else f"Model gateway error {e.code}."}
    except Exception as e:  # network, timeout, bad JSON
        return {"error": f"Model unreachable ({type(e).__name__})."}
    note = f"Answered by the {d.get('x_tier', 'unknown')} tier" + (f" ({d['x_label']})" if d.get("x_label") else "")
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        parsed = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        parsed = {}
    if not isinstance(parsed.get("when"), list):
        return {"error": "The model did not return usable JSON.", "raw": raw[:300], "note": note}
    lower = text.lower()
    kept = {k: [t for t in parsed.get(k) or [] if isinstance(t, str) and t.strip() and t.lower() in lower]
            for k in ("when", "requires")}
    dropped = [t for k in ("when", "requires") for t in parsed.get(k) or [] if t not in kept[k]]
    return {**kept, "dropped": dropped, "note": note, "raw": raw[:300]}


def _flags(rule: dict, ad: str) -> bool:
    return any(apply_rule(rule, s, ad) for s in sentences(ad))


def translate(text: str, should_flag: str, should_pass: str, engine: str, visitor: str = "") -> dict:
    out = model(text, visitor) if engine == "model" else offline(text)
    out["engine"] = engine
    if out.get("error") or not out.get("when"):
        out.setdefault("error", "No trigger words found.")
        return out
    rule = {"when": [_pattern(t) for t in out["when"]], "requires": [_pattern(t) for t in out.get("requires", [])]}
    checks = [{"example": should_flag, "expect": "flag", "ok": _flags(rule, should_flag)},
              {"example": should_pass, "expect": "pass", "ok": not _flags(rule, should_pass)}]
    return {**out, "logic": logic(rule), "checks": checks, "accepted": all(c["ok"] for c in checks)}
