"""AI summary of a comparison. The model phrases; code checks every number it states
against the registry facts and rejects the text if one is not there."""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

SYSTEM = (
    "You explain an RL experiment comparison to an engineer. Use ONLY the numbers in the facts. "
    "Write 2 or 3 short sentences. Name the slice that changed most and say which config or "
    "version difference is the likely cause. Do not invent numbers."
)
RETRY_BUSY_SECONDS = 6
NUM = re.compile(r"-?\d+(?:\.\d+)?")


def facts_lines(cmp: dict) -> list[str]:
    o = cmp["overall"]
    lines = [f"run A {cmp['a']}, run B {cmp['b']}, domain {cmp['domain']}",
             f"overall success A {o['success_a']} B {o['success_b']}; mean return A {o['return_a']} "
             f"B {o['return_b']}; hazard rate A {o['hazard_a']} B {o['hazard_b']}"]
    lines += [f"slice {s['slice']}: success A {s['a']} B {s['b']} (change {s['delta']})"
              for s in cmp["slices"]]
    lines += [f"config {k}: A {json.dumps(v['a'])} B {json.dumps(v['b'])}"
              for k, v in cmp["config_diff"].items()]
    lines += [f"{k}: A {v['a']} B {v['b']}" for k, v in cmp["version_diff"].items()]
    return lines


def _walk(x, out):
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        out.add(float(x))
    elif isinstance(x, dict):
        for v in x.values():
            _walk(v, out)
    elif isinstance(x, list):
        for v in x:
            _walk(v, out)
    elif isinstance(x, str):
        out.update(float(m) for m in NUM.findall(x))


def allowed_numbers(cmp: dict) -> set[float]:
    nums: set[float] = set()
    _walk(cmp, nums)
    for line in facts_lines(cmp):
        nums.update(float(m) for m in NUM.findall(line))
    for v in list(nums):
        nums.add(round(v * 100, 1))
        nums.add(round(abs(v), 3))
    return nums


def unsupported_numbers(text: str, cmp: dict) -> list[str]:
    cleaned = re.sub(r"run-\d+|job-\d+|@[0-9a-f]+|\br\d+\b", " ", text)
    allowed = allowed_numbers(cmp)
    bad = []
    for m in NUM.findall(cleaned):
        v = abs(float(m))
        if not any(abs(v - a) < 0.0051 for a in allowed):
            bad.append(m)
    return bad


def template(cmp: dict) -> str:
    o = cmp["overall"]
    worst = min(cmp["slices"], key=lambda s: s["delta"])
    best = max(cmp["slices"], key=lambda s: s["delta"])
    parts = [f"{cmp['b']} vs {cmp['a']}: overall success {o['success_a']} -> {o['success_b']}, "
             f"mean return {o['return_a']} -> {o['return_b']}."]
    if worst["delta"] < 0:
        parts.append(f"Largest drop is slice {worst['slice']} ({worst['a']} -> {worst['b']}, "
                     f"hazard rate {worst['hazard_a']} -> {worst['hazard_b']}).")
    if best["delta"] > 0:
        parts.append(f"Largest gain is slice {best['slice']} ({best['a']} -> {best['b']}).")
    if cmp["config_diff"]:
        parts.append("Config differences: " + "; ".join(
            f"{k} {json.dumps(v['a'])} -> {json.dumps(v['b'])}" for k, v in cmp["config_diff"].items())
                     + ".")
    return " ".join(parts)


def gateway_chat(system: str, prompt: str, visitor: str = "") -> tuple[str, str, str]:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        raise RuntimeError("LLM_GATEWAY_URL not set")
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": 160}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=int(os.environ.get("LLM_TIMEOUT", "75"))) as r:
        d = json.loads(r.read())
    return d["choices"][0]["message"]["content"].strip(), d.get("x_tier", "unknown"), d.get("x_label", "")


def _limit_label(e: urllib.error.HTTPError) -> str:
    try:
        err = json.loads(e.read())["error"]
        return f"gateway: {err.get('message') or err.get('limit')}; code-written summary"
    except Exception:
        return f"gateway HTTP {e.code}; code-written summary"


def summarise(cmp: dict, visitor: str = "", chat=gateway_chat) -> dict:
    base = template(cmp)
    prompt = "Facts:\n" + "\n".join(facts_lines(cmp))
    for attempt in (1, 2):
        try:
            text, tier, label = chat(SYSTEM, prompt, visitor)
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt == 1:
                time.sleep(RETRY_BUSY_SECONDS)
                continue
            return {"text": base, "source": "template", "tier": None, "label": _limit_label(e),
                    "rejected": []}
        except Exception as e:
            return {"text": base, "source": "template", "tier": None,
                    "label": f"gateway unreachable ({type(e).__name__}); code-written summary",
                    "rejected": []}
    bad = unsupported_numbers(text, cmp)
    if bad or not text:
        return {"text": base, "source": "template", "tier": tier,
                "label": f"{tier} model text rejected: it stated {', '.join(bad) or 'nothing'} "
                         "which is not in the registry; showing the code-written summary",
                "rejected": bad, "rejected_text": text}
    return {"text": text, "source": "model", "tier": tier, "label": label, "rejected": []}
