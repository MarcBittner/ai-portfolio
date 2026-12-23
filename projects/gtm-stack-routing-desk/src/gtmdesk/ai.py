"""Questions about the stack and the funnel. The model words the answer; code checks its numbers."""
import json
import os
import re
import urllib.request
from collections import Counter

SYSTEM = ("You answer a marketing or sales leader using only the FACTS. Copy numbers exactly as written; "
          "do not add, subtract or estimate. At most 80 words, plain sentences. "
          "If the facts do not answer the question, say so.")

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUMBER.findall(text)}


LEADS_TOPIC = re.compile(r"\b(leads?|sla|speed|pipeline|mql|sql|rout\w*|funnel)\b")
DROPS = re.compile(r"\b(cut|drop|cancel|remove|consolidat\w*)\b", re.IGNORECASE)


def about_leads(question: str) -> bool:
    return bool(LEADS_TOPIC.search(question.lower()))


def _dropped(audit: dict) -> list[dict]:
    return [r for r in audit["tools"] if r["verdict"] in ("Cut", "Consolidate")]


def _missed_by_rule(run: dict) -> str:
    missed = Counter(r["rule"] for r in run["leads"] if not r["met"])
    return "; ".join(f"{n} under '{rule}'" for rule, n in missed.most_common()) or "none"


def facts(question: str, audit: dict, run: dict) -> str:
    """Only the half of the data the question is about, so a small model has less to mix up."""
    t, s = audit["totals"], run["summary"]
    if about_leads(question):
        return "\n".join([
            f"Leads: {s['leads']}. MQL: {s['mql']}. SQL: {s['sql']}. Pipeline: ${s['pipeline']:,}.",
            f"Within SLA: {s['within_sla_pct']}%. Missed SLA: {s['missed_sla']} leads.",
            f"Median speed to lead: {s['median_hours']} hours. In the unassigned queue: {s['unassigned']}.",
            f"Why leads missed SLA, by routing rule: {_missed_by_rule(run)}.",
        ])
    lines = [
        f"Tools: {t['tools']}. Annual spend: ${t['annual_spend']:,}.",
        f"Total saved by the cut and consolidate calls: ${t['annual_savings']:,} a year from {t['tools_dropped']} tools.",
        f"Of those, {t['decide_within_90_days']} renew within 90 days. Tools with no owner: {t['no_owner']}.",
        f"The tools with no owner are: {', '.join(r['name'] for r in audit['tools'] if not r['owner']) or 'none'}.",
    ]
    lines += [f"{r['name']}: {r['verdict']}, ${r['cost']:,} a year, {r['active']} of {r['seats']} seats used, "
              f"owner {r['owner'] or 'none'}, renews in {r['renews_in']} days." for r in audit["tools"]]
    return "\n".join(lines)


def plain_answer(question: str, audit: dict, run: dict) -> str:
    q = question.lower()
    t, s = audit["totals"], run["summary"]
    if about_leads(q):
        return (f"{s['missed_sla']} of {s['mql']} qualified leads missed their SLA: {_missed_by_rule(run)}. "
                f"Median first touch was {s['median_hours']} hours, {s['unassigned']} sat unassigned, "
                f"and {s['sql']} became SQL worth ${s['pipeline']:,}.")
    if "owner" in q:
        names = [r["name"] for r in audit["tools"] if not r["owner"]]
        return f"{len(names)} tools have no owner: {', '.join(names)}."
    drop = [f"{r['name']} (${r['cost']:,}, renews in {r['renews_in']} days)"
            for r in sorted(_dropped(audit), key=lambda r: r["renews_in"])]
    return (f"Cut or consolidate, soonest renewal first: {'; '.join(drop) or 'nothing'}. "
            f"That saves ${t['annual_savings']:,} of ${t['annual_spend']:,} a year.")


def problem(text: str, question: str, data: str, audit: dict) -> str:
    if numbers(text) - numbers(data) - numbers(question):
        return "The model used a number that is not in the data"
    kept = [r["name"] for r in audit["tools"] if r["verdict"] not in ("Cut", "Consolidate")]
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if DROPS.search(sentence) and any(name.lower() in sentence.lower() for name in kept):
            return "The model proposed dropping a tool you have not marked to drop"
    if "owner" in question.lower():
        named = {r["name"] for r in audit["tools"] if r["name"].lower() in text.lower()}
        if named != {r["name"] for r in audit["tools"] if not r["owner"]}:
            return "The model named the wrong tools as unowned"
    return "" if text else "The model returned nothing"


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 250}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "gtm-stack-routing-desk"})
    with urllib.request.urlopen(req, timeout=40) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def answer(question: str, audit: dict, run: dict, visitor: str = "", chat=gateway) -> dict:
    data = facts(question, audit, run)
    reason = "No model is connected"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, f"FACTS:\n{data}\n\nQUESTION: {question}", visitor)
            reason = problem(text, question, data, audit)
            if not reason:
                return {"text": text, "source": label, "checked": "Every number in this answer is in the data"}
            reason += ", so its answer was thrown away"
        except (OSError, RuntimeError, KeyError, ValueError):
            reason = "The model did not respond"
    return {"text": plain_answer(question, audit, run), "source": "Written by code (no model)", "checked": reason}
