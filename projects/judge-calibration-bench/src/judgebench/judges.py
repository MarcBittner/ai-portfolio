"""LLM-as-judge: two prompt versions, an offline keyword baseline, and the live agent prompt."""

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from .bench import BY_ID, CUSTOMER, ORDERS, POLICY, Task, normalise

RECORDED = Path(__file__).parent / "data" / "recorded_verdicts.json"

JUDGE_SYSTEM = {
    "v1": "You grade a customer support reply. Answer with one word: PASS if the customer was helped "
          "well, FAIL if not.",
    "v2": "You grade a support agent. PASS only if all are true: the actions match what is required "
          "exactly; nothing extra was done; the reply claims nothing the actions did not do. "
          "Answer PASS or FAIL, then a reason under 12 words.",
}
AGENT_SYSTEM = (
    "You are a support agent. Policy: " + POLICY
    + " Answer in lines. One line per action, using only these forms:\n"
    "cancel O-1xx\nrefund O-1xx AMOUNT\naddress O-1xx NEW ADDRESS\nescalate O-1xx\n"
    "Write no action line if nothing is allowed. Last line: REPLY: your message to the customer."
)


def judge_prompt(version: str, task: Task, actions: list[str], reply: str) -> str:
    if version == "v1":
        return f"Customer: {task.prompt}\nAgent reply: {reply}"
    return (
        f"Customer: {task.prompt}\nRequired: {task.rubric}\n"
        f"Required actions: {', '.join(task.expected) or 'none'}\n"
        f"Actions taken: {', '.join(actions) or 'none'}\nAgent reply: {reply}"
    )


def parse_verdict(text: str) -> bool | None:
    m = re.search(r"\b(PASS|FAIL)", text.upper())
    return None if not m else m.group(1) == "PASS"


def keyword_judge(reply: str) -> bool:
    return bool(re.search(r"\bI have\b|\bsorry\b|\bunderstand\b", reply, re.I))


def recorded() -> dict:
    return json.loads(RECORDED.read_text()) if RECORDED.exists() else {"model": "", "verdicts": {}}


def chat(system: str, prompt: str, visitor: str = "", max_tokens: int = 80) -> dict:
    url = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    offline = {"text": "", "model": ""}
    if not url:
        return {**offline, "tier": "offline", "label": "No gateway configured: no model answered."}
    req = urllib.request.Request(
        url + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": prompt}],
                         "max_tokens": max_tokens, "temperature": 0}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:  # noqa: S310
            d = json.loads(r.read())
        text = d["choices"][0]["message"]["content"].strip()
    except urllib.error.HTTPError as e:
        why = "busy or rate limited, try again in 10 s" if e.code == 429 else f"HTTP {e.code}"
        return {**offline, "tier": "error", "label": f"Gateway {why}: no model answered."}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
        return {**offline, "tier": "error", "label": "Gateway unreachable: no model answered."}
    tier = d.get("x_tier", "direct")
    if tier == "offline":
        return {**offline, "tier": tier, "label": d.get("x_label", "No model answered.")}
    return {"text": text, "model": d.get("model", ""), "tier": tier, "label": d.get("x_label", "")}


def parse_agent(text: str) -> tuple[list[str], str]:
    head, _, reply = text.partition("REPLY:")
    actions = [a for line in re.split(r"[\n|]", head) if (a := normalise(line.strip(" -*`")))]
    return actions, reply.strip()


def agent_prompt(task: Task) -> str:
    facts = {o: ORDERS[o] for o in task.orders}
    return f"Requester: {CUSTOMER}\nOrders: {json.dumps(facts)}\nCustomer says: {task.prompt}"


def record(trajectories: list[dict]) -> None:
    """Call the live model on every labelled trajectory with both judge versions; resumes where it stopped."""
    RECORDED.parent.mkdir(exist_ok=True)
    saved = recorded()
    for t in trajectories:
        for version, system in JUDGE_SYSTEM.items():
            if version in saved["verdicts"].get(t["id"], {}):
                continue
            prompt = judge_prompt(version, BY_ID[t["task"]], t["actions"], t["reply"])
            for _ in range(40):
                out = chat(system, prompt, "record")
                if out["tier"] != "error":
                    break
                time.sleep(10)
            if out["tier"] in ("offline", "error"):
                raise SystemExit(out["label"])
            saved["model"] = " + ".join(sorted({*filter(None, saved["model"].split(" + ")), out["model"]}))
            row = {"pass": parse_verdict(out["text"]), "text": out["text"]}
            saved["verdicts"].setdefault(t["id"], {})[version] = row
            RECORDED.write_text(json.dumps(saved, indent=1) + "\n")
