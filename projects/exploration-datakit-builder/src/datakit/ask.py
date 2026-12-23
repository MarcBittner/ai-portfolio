"""A plain request becomes the data set filter. A model may propose it; code checks it against the request."""
import json
import os
import re
import urllib.request

from .query import clean

WORDS = {"cu": r"copper|\bcu\b", "co": r"cobalt|\bco\b", "ni": r"nickel|\bni\b"}
NUMBER = r"(\d+(?:\.\d+)?)"
DEEPER = r"(?:below|deeper than|under|beneath)"
SHALLOWER = r"(?:above|shallower than|within|in the top|less than|down to)"


def rules(text: str, prospects: list[str]) -> dict:
    low = text.lower()
    spec = {"element": next((e for e, pattern in WORDS.items() if re.search(pattern, low)), "cu"), "prospect": ""}
    spec["prospect"] = next((p for p in prospects if p.lower() in low), "")
    grade = re.search(NUMBER + r"\s*(%|percent|ppm)", low)
    if grade:
        spec["min_pct"] = float(grade[1]) * (1e-4 if grade[2] == "ppm" else 1)
    depth = r"\s+(?:the\s+)?" + NUMBER + r"\s*(?:m\b|metres|meters)"
    if found := re.search(DEEPER + depth, low):
        spec["min_depth"] = float(found[1])
    if found := re.search(SHALLOWER + depth, low):
        spec["max_depth"] = float(found[1])
    return spec


def check(proposed: dict, text: str, prospects: list[str]) -> dict:
    """Reject a filter that names an unknown prospect or a number the person did not type."""
    # Small models pad unasked limits with 0.
    spec = clean({k: v for k, v in proposed.items()
                  if k in ("element", "prospect", "min_pct", "min_depth", "max_depth") and v != 0})
    if spec["prospect"] and spec["prospect"] not in prospects:
        raise ValueError("unknown prospect")
    typed = [float(n) for n in re.findall(NUMBER, text)]
    for key in ("min_pct", "min_depth", "max_depth"):
        allowed = typed + [n * 1e-4 for n in typed] if key == "min_pct" else typed
        if key in spec and not any(abs(spec[key] - n) < 1e-9 for n in allowed):
            raise ValueError(f"{key} is not a number from the request")
    wanted = rules(text, prospects)
    lost = [k for k in wanted if wanted[k] not in ("", None) and spec.get(k) in ("", None)]
    if lost:
        raise ValueError(f"left out {', '.join(lost)}")
    return spec


def gateway(text: str, prospects: list[str]) -> tuple[str, str]:
    system = ("Turn a geologist's request into JSON with keys element (cu, co or ni), prospect (one of "
              f"{prospects} or empty), min_pct (grade in percent), min_depth and max_depth (metres down hole). "
              "Omit a number that was not asked for. Reply with JSON only.")
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": text}],
                         "max_tokens": 150}).encode(),
        headers={"content-type": "application/json", "user-agent": "exploration-datakit-builder"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


def ask(text: str, prospects: list[str], chat=gateway) -> dict:
    reason = "no model configured"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            reply, label = chat(text, prospects)
            found = re.search(r"\{.*\}", reply, re.DOTALL)
            if not found:
                raise ValueError("no JSON in the reply")
            return {"spec": check(json.loads(found[0]), text, prospects), "read_by": label, "note": ""}
        except (OSError, RuntimeError, KeyError, TypeError, ValueError) as error:
            reason = f"model not used: {error}"[:120]
    return {"spec": clean(rules(text, prospects)), "read_by": "built-in rules", "note": reason}
