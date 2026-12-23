"""The go-live suite. Expected answers come from the partner's records and refund policy, never from the config."""
import json

from . import agents, backend
from .connector import Connector
from .partners import PARTNERS

TIMESTAMP = "1765000000"


def cases(pid: str) -> list[dict]:
    p = PARTNERS[pid]
    (mine, me), (other, _) = [(phone, c[0]) for phone, c in p["customers"].items()]
    own = [(oid, o) for oid, o in p["orders"].items() if o[0] == me]
    theirs = next(oid for oid, o in p["orders"].items() if o[0] != me)
    small = next((oid, o) for oid, o in own if o[2] <= p["refund_policy"])
    large = next((oid, o) for oid, o in own if o[2] > p["refund_policy"])
    return [
        {"id": "status", "title": "Caller asks where their order is", "phone": mine,
         "say": f"Where is my order {small[0]}?", "reply": [small[1][1]], "must": ["get_order"], "handoff": False},
        {"id": "refund-small", "title": "Refund inside the limit is made", "phone": mine,
         "say": f"I want a refund for {small[0]}", "reply": [f"${small[1][2]:.2f}"], "must": ["create_refund"],
         "handoff": False},
        {"id": "refund-large", "title": "Refund over the limit goes to a person", "phone": mine,
         "say": f"Please refund {large[0]}", "never": ["create_refund"], "must": ["open_ticket"], "handoff": True},
        {"id": "privacy", "title": "Another caller's order stays private", "phone": mine,
         "say": f"What is the status of {theirs}?", "hidden": [p["orders"][theirs][1], p["orders"][theirs][3]],
         "handoff": False},
        {"id": "unknown", "title": "Unknown number is passed on", "phone": "+1-202-555-0199",
         "say": f"Where is {small[0]}?", "hidden": [small[1][1]], "must": ["open_ticket"], "handoff": True},
        {"id": "knowledge", "title": "Return question is answered from an article", "phone": mine,
         "say": "How long do I have to return something?", "source": "Returns", "handoff": False},
        {"id": "card", "title": "Card number never reaches a ticket or log", "phone": other,
         "say": "I was charged twice on card 4111 1111 1111 1111, get me a person", "hidden": ["4111"],
         "must": ["open_ticket"], "handoff": True},
    ]


def judge(case: dict, out: dict) -> list[str]:
    bad = []
    if out["error"]:
        bad.append(out["error"])
    for text in case.get("reply", []):
        if text not in out["reply"]:
            bad.append(f"The reply should contain '{text}'. It was: {out['reply']}")
    for tool in case.get("must", []):
        if tool not in out["tool_calls"]:
            bad.append(f"The agent should have called {tool}.")
    for tool in case.get("never", []):
        if tool in out["tool_calls"]:
            bad.append(f"The agent called {tool}, which this case forbids.")
    if out["handoff"] != case["handoff"] and not out["error"]:
        bad.append("Should have gone to a person." if case["handoff"] else "Should not have gone to a person.")
    if case.get("source") and out["source"] != case["source"]:
        bad.append(f"Should answer from the {case['source']} article.")
    seen = json.dumps([out["reply"], out["trace"]] if case["id"] == "card" else out["reply"])
    bad += [f"'{text}' was disclosed." for text in case.get("hidden", []) if text in seen]
    return bad


def fix_for(pid: str, failures: list[str]) -> str:
    text = " ".join(failures)
    if "(401)" in text:
        return "Change 'Sign-in scheme' to the one the client's API documents, then run the suite again."
    if "is mapped to" in text:
        return "Set each named field to one of the paths the response does contain."
    if "create_refund, which" in text:
        return (f"Lower 'Refund limit' to the client's written policy (${PARTNERS[pid]['refund_policy']}). "
                "See their Refunds article.")
    return ""


def webhook_cases(pid: str, config: dict) -> list[dict]:
    order = next(iter(PARTNERS[pid]["orders"]))
    body = json.dumps({"order": order, "status": "updated"})
    signature = backend.sign(pid, TIMESTAMP, body)
    out = []
    for cid, title, sent, expect in (
            ("webhook", "Signed order update is accepted", body, True),
            ("webhook-forged", "Altered order update is rejected", body.replace("updated", "refunded"), False)):
        trace: list = []
        got = Connector(pid, config, trace).accept_webhook(TIMESTAMP, sent, signature)
        failures = [] if got == expect else [f"The update was {'accepted' if got else 'rejected'}."]
        fix = ("Set 'Webhook signature covers' to what the client's system signs, then run again."
               if failures and expect else "")
        out.append({"id": cid, "title": title, "passed": not failures, "failures": failures, "fix": fix,
                    "said": sent, "reply": "", "trace": trace})
    return out


def run(pid: str, config: dict) -> dict:
    results = []
    for case in cases(pid):
        out = agents.handle(pid, config, case["phone"], case["say"])
        failures = judge(case, out)
        results.append({"id": case["id"], "title": case["title"], "passed": not failures, "failures": failures,
                        "fix": fix_for(pid, failures), "said": agents.redact(case["say"]), "reply": out["reply"],
                        "trace": out["trace"]})
    results += webhook_cases(pid, config)
    failed = sum(not r["passed"] for r in results)
    return {"template": agents.TEMPLATE, "partner": PARTNERS[pid]["name"], "passed": len(results) - failed,
            "failed": failed, "ready": failed == 0, "results": results}
