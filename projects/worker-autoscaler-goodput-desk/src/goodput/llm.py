"""The shared LLM gateway. The model proposes and phrases; code parses, gates and simulates what it says."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass

from .scenarios import Policy, Scenario

# the gateway may queue 35 s and then generate for 90 s
TIMEOUT = 150
ADVISOR_SYSTEM = ("You tune a worker autoscaler. Reply with one JSON object and nothing else: only the fields to change, plus \"why\" (under 20 words). "
                  "Fields: min_workers, max_workers, backlog_per_worker, warm_pool, spot_share (0 to 1), isolation (container|sandbox|microvm), "
                  "sharing (none|partition|timeslice), tenant_cap (0.1 to 1), checkpoint (true|false).")
NOTE_SYSTEM = ("Write a blameless postmortem note in at most two short sentences: what happened to the task and what prevents repeat loss. "
               "Use only the facts given. Do not add numbers that are not in the facts.")


@dataclass
class Reply:
    text: str
    tier: str
    label: str


def chat(system: str, prompt: str, visitor: str, max_tokens: int) -> Reply:
    base = os.environ.get("LLM_GATEWAY_URL", "").rstrip("/")
    if not base:
        return Reply("", "offline", "no model gateway configured")
    body = json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "max_tokens": max_tokens}).encode()
    req = urllib.request.Request(base + "/v1/chat/completions", data=body, headers={"content-type": "application/json", "x-visitor-id": visitor})
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                data = json.loads(resp.read())
            tier, label = str(data.get("x_tier", "")), str(data.get("x_label", ""))
            if tier == "offline":
                return Reply("", "offline", label or "gateway offline tier")
            return Reply(data["choices"][0]["message"]["content"].strip(), tier, label)
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt == 1:
                time.sleep(10)
                continue
            return Reply("", "offline", f"gateway busy or limited (HTTP {exc.code})")
        except TimeoutError:
            return Reply("", "offline", f"model too slow (no answer in {TIMEOUT} s)")
        except (urllib.error.URLError, ValueError, KeyError, OSError):
            return Reply("", "offline", "gateway unreachable")


def advisor_prompt(sc: Scenario, current: Policy, result: dict, goal: str) -> str:
    waits = "; ".join(f"{t['name']} p95 wait {t['p95_wait']}s, SLO {t['slo']}s, {'trusted' if t['trusted'] else 'UNTRUSTED'}" for t in result["tenants"])
    return (f"Pool: {sc.kind}, quota {sc.quota}, budget ${sc.budget_per_hour}/h.\nCurrent: {json.dumps(asdict(current))}\n"
            f"Observed: {waits}. Utilization {result['utilization_pct']}%, retried {result['retried']}.\nOperator goal: {goal}\n"
            "isolation is never \"none\": use container, sandbox or microvm."
            + (" This pool has no accelerator: leave sharing out." if sc.kind == "cpu" else ""))


def parse_changes(text: str) -> tuple[dict, str]:
    match = re.search(r"\{[^{}]*\}", text, re.S)
    if not match:
        raise ValueError("the reply holds no JSON object")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        raise ValueError("the reply is not valid JSON") from None
    why = str(data.pop("why", ""))[:200]
    return data, why


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 600 and set(re.findall(r"\d+", reply)) <= set(re.findall(r"\d+", facts))


def note_facts(result: dict) -> tuple[str, str]:
    tr = result["trace"]
    story = "; ".join(f"{e['event']}: {e['detail']}" for e in tr["events"])
    facts = f"Tenant {tr['tenant']}, task {tr['task']}, {tr['attempts']} attempt(s). {story}. Wasted work across the pool: {result['wasted_task_seconds']} task-seconds."
    if tr["attempts"] > 1:
        template = (f"Task {tr['task']} of {tr['tenant']} lost its worker and needed {tr['attempts']} attempts; the event history replayed it with backoff and no operator action. "
                    f"The pool wasted {result['wasted_task_seconds']} task-seconds; heartbeat checkpoints and a lower spot share bound that loss.")
    else:
        template = f"Task {tr['task']} of {tr['tenant']} had the longest queue wait and completed on the first attempt. No work was lost to retries."
    return facts, template
