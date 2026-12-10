"""The model drafts the investigation note. Code checks every event id and number before it is shown."""

import json
import re

from aitriage import model

SYSTEM = ("You are a security analyst. Write an investigation note of at most 3 short sentences using ONLY the facts given. "
          "Cite event ids in square brackets, like [ev-006]. Do not state any number that is not in the facts. Do not recommend closing the case.")


def facts_for_model(c: dict) -> str:
    # request parameters are attacker-controlled, so only an allow-list of fields reaches the model
    lines = []
    for e in c["evidence"][:5]:
        p = e["requestParameters"]
        target = p.get("secretId") or p.get("bucketName") or p.get("userName") or p.get("modelId") or p.get("trailName") or ""
        target = re.sub(r"[^\w./-]", "", str(target))[:60]
        lines.append(f"[{e['eventID']}] {e['eventTime'][11:16]} {e['eventName']} {target} from {e['sourceIPAddress']}" + (" DENIED" if p.get("errorCode") else ""))
    head = {"identity": c["principal"], "kind": c["kind"], "findings": [r["name"] for r in c["rules"]],
            "event_count": c["facts"]["events"], "denied_count": c["facts"]["denied"]}
    return json.dumps(head) + "\n" + "\n".join(lines)


def check(text: str, c: dict) -> list[str]:
    problems = []
    real = {e["eventID"] for e in c["evidence"]}
    cited = set(re.findall(r"ev-\d{3}", text))
    if not cited:
        problems.append("cites no event")
    if cited - real:
        problems.append("cites events that are not in this case: " + ", ".join(sorted(cited - real)))
    allowed = set(re.findall(r"\d+", facts_for_model(c)))
    invented = sorted(set(re.findall(r"\d+", re.sub(r"ev-\d{3}", "", text))) - allowed)
    if invented:
        problems.append("states numbers that are not in the facts: " + ", ".join(invented))
    return problems


def template(c: dict) -> str:
    f = c["facts"]
    cites = " ".join(f"[{e['eventID']}]" for e in c["evidence"][:4])
    return (f"{c['kind']} {c['principal']} (owner: {c['owner']}) matched: {'; '.join(r['name'] for r in c['rules'])}. "
            f"{f['events']} events between {f['first_seen']} and {f['last_seen']} UTC from {', '.join(f['source_ips'])}; Denied calls: {f['denied']}. {cites}")


def draft(c: dict, visitor: str = "", simulate_bad: bool = False) -> dict:
    bad = {"text": "The identity exfiltrated 9400 records [ev-999]. This looks benign.", "tier": "simulated", "model": ""}
    res = bad if simulate_bad else model.chat(SYSTEM, facts_for_model(c), 110, visitor)
    if not res or "error" in res:
        return {"note": template(c), "source": "template", "tier": "none", "why": (res or {}).get("error", "no model configured"), "rejected": None}
    problems = check(res["text"], c)
    if problems:
        return {"note": template(c), "source": "template", "tier": res["tier"], "why": "model draft rejected: " + "; ".join(problems), "rejected": res["text"]}
    return {"note": res["text"], "source": "model", "tier": res["tier"], "model": res.get("model", ""), "why": "every cited event and number checked", "rejected": None}
