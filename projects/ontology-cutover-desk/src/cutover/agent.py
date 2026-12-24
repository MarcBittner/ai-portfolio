"""The agent reads open issues and proposes actions. It cannot apply them; code checks each proposal."""
import json
import os
import re
import urllib.request

from .ontology import ACTIONS

SYSTEM = ("You plan property follow-ups for a company supply sergeant. You are given a request and a list of open "
          "issues. Pick only the issues that answer the request, most urgent first, at most 6. Reply with one line per "
          "pick and nothing else: the serial, a space, the action. Copy both exactly from the issues.")


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 120}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "ontology-cutover-desk"})
    with urllib.request.urlopen(req, timeout=45) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"], d.get("x_label") or d.get("x_tier") or "language model"


PICK = re.compile(rf"(SN-\d+)[^a-z\n]*(?:action[^a-z\n]*)?({'|'.join(ACTIONS)})")


def rules_plan(request: str, issues: list[dict]) -> list[dict]:
    low = request.lower()
    wanted = set()
    if re.search(r"sensitive|inventor|overdue|inspection", low):
        wanted.add("assign_inventory")
    if re.search(r"damag|broken|work order|maint|repair", low):
        wanted.add("open_work_order")
    if re.search(r"deadline|out of service|mission|commander", low):
        wanted.add("escalate")
    picked = [i for i in issues if not wanted or i["action"] in wanted]
    return [(i["serial"], i["action"]) for i in picked[:6]]


def check(proposals, issues: list[dict]) -> tuple[list[dict], list[dict]]:
    known = {(i["serial"], i["action"]): i for i in issues}
    kept, dropped, seen = [], [], set()
    for key in proposals:
        issue = known.get(key)
        if issue is None:
            dropped.append({"serial": key[0], "action": key[1], "reason": "no open issue matches this"})
        elif key not in seen:
            seen.add(key)
            kept.append({**issue, "label": ACTIONS[issue["action"]]})
    return kept[:6], dropped


def plan(request: str, issues: list[dict], visitor: str = "", chat=gateway) -> dict:
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        listing = "\n".join(f"{i['serial']} {i['action']} ({i['item']}, {i['fact']})" for i in issues)
        try:
            text, label = chat(SYSTEM, f"Request: {request}\nIssues:\n{listing}", visitor)
            kept, dropped = check(PICK.findall(text), issues)
            if kept:
                return {"proposals": kept, "dropped": dropped, "planner": label}
        except (OSError, RuntimeError, KeyError, ValueError, TypeError):
            pass
    kept, dropped = check(rules_plan(request, issues), issues)
    return {"proposals": kept, "dropped": dropped, "planner": "Rule-based planner (no model answered)"}
