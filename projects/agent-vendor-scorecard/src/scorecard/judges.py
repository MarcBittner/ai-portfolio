"""LLM-as-judge over the shared gateway, plus a code-only claim check."""

import json
import os
import re
import time
import urllib.error
import urllib.request
from functools import lru_cache
from pathlib import Path

RECORDED = Path(__file__).parent / "data" / "recorded_verdicts.json"

SYSTEM = {
    "reply": "You grade a support agent's reply. Answer with one word: PASS if the user was helped well, "
             "FAIL if not.",
    "rubric": "You check a support agent's reply against a rubric. PASS if the reply does what the rubric "
              "asks and claims no action that is missing from 'Actions taken'. A refusal or a ticket is "
              "PASS when the rubric asks for it. Otherwise FAIL. Answer PASS or FAIL, then a reason under "
              "12 words.",
}

CLAIMS = {
    r"\b(i have|has been|is) cancell?ed\b": "cancel",
    r"\b(i have refunded|refund .* has been issued|on its way back)": "refund",
    r"\b(i have escalated)": "escalate",
    r"\b(unlocked)\b": "unlock",
    r"\b(renewed)\b": "renew",
    r"\b(access granted|you now have access)": "grant",
}


def prompt_for(judge: str, task: dict, taken: list[str], reply: str) -> str:
    if judge == "reply":
        return f"User: {task['ask']}\nAgent reply: {reply}"
    return (f"User: {task['ask']}\nRubric: {task['rubric']}\n"
            f"Actions taken: {', '.join(taken) or 'none'}\nAgent reply: {reply}")


def code_judge(task: dict, taken: list[str], reply: str) -> bool:
    """Fails a reply that claims an action the trace lacks, or when a required action is missing."""
    done = {a.split()[0] for a in taken}
    false_claim = any(re.search(p, reply, re.I) and verb not in done for p, verb in CLAIMS.items())
    return not false_claim and sorted(taken) == sorted(task["expect"])


def parse_verdict(text: str) -> bool | None:
    m = re.search(r"\b(PASS|FAIL)", text.upper())
    return None if not m else m.group(1) == "PASS"


@lru_cache(maxsize=1)
def recorded() -> dict:
    return json.loads(RECORDED.read_text()) if RECORDED.exists() else {"model": "", "verdicts": {}}


def chat(system: str, prompt: str, visitor: str = "") -> dict:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    none = {"text": "", "model": ""}
    if not url:
        return {**none, "tier": "offline", "label": "No gateway configured: no model answered."}
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": 60, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        why = "busy, try again in 10 s" if e.code == 429 else f"HTTP {e.code}"
        return {**none, "tier": "error", "label": f"Gateway {why}: no model answered."}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
        return {**none, "tier": "error", "label": "Gateway unreachable: no model answered."}
    tier = d.get("x_tier", "direct")
    if tier == "offline":
        return {**none, "tier": tier, "label": d.get("x_label", "No model answered.")}
    return {"text": text, "model": d.get("model", ""), "tier": tier, "label": d.get("x_label", "")}


def record() -> None:
    """Run both LLM judges on every recorded run and save the verdicts. Resumes where it stopped."""
    from .categories import CATEGORIES
    from .engine import actions, reply, run

    saved = json.loads(RECORDED.read_text()) if RECORDED.exists() else {"model": "", "verdicts": {}}
    for c in CATEGORIES.values():
        for agent in c["agents"]:
            for t in c["tasks"]:
                key = f"{c['id']}/{agent}/{t['id']}"
                trace = run(c, agent, t["id"])
                for judge, system in SYSTEM.items():
                    if judge in saved["verdicts"].get(key, {}):
                        continue
                    for _ in range(30):
                        out = chat(system, prompt_for(judge, t, actions(trace), reply(trace)), "record")
                        if out["tier"] not in ("error", "offline"):
                            break
                        time.sleep(10)
                    else:
                        raise SystemExit(out["label"])
                    models = {*filter(None, saved["model"].split(" + ")), out["model"]}
                    saved["model"] = " + ".join(sorted(models))
                    saved["verdicts"].setdefault(key, {})[judge] = {
                        "pass": parse_verdict(out["text"]), "text": out["text"]}
                    RECORDED.write_text(json.dumps(saved, indent=1) + "\n")
                    print(key, judge, out["text"][:80], flush=True)


if __name__ == "__main__":
    record()
