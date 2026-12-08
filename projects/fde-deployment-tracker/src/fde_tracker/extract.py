"""Call notes -> structured items. Every item carries the verbatim sentence it came from."""
from __future__ import annotations

import re
from typing import Any

TAGS: dict[str, re.Pattern[str]] = {
    "sso": re.compile(r"\b(SSO|SAML|Okta|Entra|single sign[- ]on)\b", re.I),
    "data_residency": re.compile(
        r"\b(data residency|stay in the (EU|UK|US)|(EU|UK)[- ](only|region)|in-region)\b", re.I),
    "pii": re.compile(r"\b(PII|patient|personal data|GDPR|HIPAA|card numbers?|email addresses)\b", re.I),
    "ip_allowlist": re.compile(r"\b(allow-?list|VPN|firewall|static IPs?|egress IPs?)\b", re.I),
    "rate_limit": re.compile(r"\b(rate limit|throttl\w+)\b", re.I),
    "legacy_format": re.compile(r"\b(XML|SOAP|SFTP|flat file|fixed-width)\b", re.I),
    "security_review": re.compile(r"\b(security review|pen ?test|SOC ?2|questionnaire|DPA)\b", re.I),
    "training": re.compile(r"\b(train(ing)?|enablement|runbook|handover|on-?call)\b", re.I),
    "secret_rotation": re.compile(r"\brotat\w+ (the )?(signing )?(secret|key|keys|credentials?)\b", re.I),
    "sla": re.compile(r"\b(SLA|uptime|p95)\b", re.I),
}
BLOCKER = re.compile(r"\b(blocked|waiting on|can't|cannot|not approved|no access|pending)\b", re.I)
REQUEST = re.compile(r"\b(please|can you|could you|send us)\b", re.I)
COMMIT = re.compile(r"\b(we'll|we will|I'll|I will)\b", re.I)
REQUIRE = re.compile(r"\b(must|need|needs|require\w*|have to|has to|only|hard)\b", re.I)
DUE = re.compile(r"\bby (\d{4}-\d{2}-\d{2})\b")
NUMBER_RATE = re.compile(r"(\d+)\s?(?:requests|req)/min", re.I)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _kind(s: str, due: str | None) -> str:
    if BLOCKER.search(s):
        return "blocker"
    if due or COMMIT.search(s) or REQUEST.search(s):
        return "commitment"
    if REQUIRE.search(s):
        return "requirement"
    return "context"


def _owner(note: dict[str, Any], s: str) -> str:
    asks = bool(REQUEST.search(s))
    mine = note["side"] == "fde"
    if asks:
        mine = not mine
    return "FDE" if mine else f"Customer ({note['who']})"


def extract_rules(notes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items = []
    for note in notes:
        for s in sentences(note["text"]):
            due = DUE.search(s)
            due_s = due.group(1) if due else None
            for tag, rx in TAGS.items():
                if rx.search(s):
                    items.append({
                        "id": f"{note['id']}:{tag}", "tag": tag, "kind": _kind(s, due_s),
                        "owner": _owner(note, s), "due": due_s, "quote": s,
                        "source": note["id"], "date": note["date"], "origin": "rules",
                    })
    return items


def grounded(item: dict[str, Any], notes: list[dict[str, Any]]) -> bool:
    note = next((n for n in notes if n["id"] == item["source"]), None)
    return bool(note) and item["quote"] in note["text"]


def propose_with_model(notes: list[dict[str, Any]], known: list[dict[str, Any]],
                       visitor: str = "") -> tuple[list[dict[str, Any]], str]:
    """Ask the gateway model for extra items; keep only those a validator can ground."""
    from . import llm

    text = "\n".join(f"[{n['id']}] {n['text']}" for n in notes)
    reply = llm.chat(
        "You read customer call notes. Reply with JSON only: a list of "
        '{"note":"<id>","tag":"<one of ' + ",".join(TAGS) + '>","quote":"<exact sentence>"}. '
        "Quote sentences exactly as written.", text, visitor, 500)
    if reply is None:
        return [], llm.source_label(None)
    import json

    try:
        raw = json.loads(reply.text[reply.text.index("["): reply.text.rindex("]") + 1])
    except (ValueError, json.JSONDecodeError):
        return [], llm.source_label(reply, used_fallback=True)
    have = {(i["source"], i["tag"], i["quote"]) for i in known}
    out = []
    for r in raw if isinstance(raw, list) else []:
        if not isinstance(r, dict) or r.get("tag") not in TAGS:
            continue
        note = next((n for n in notes if n["id"] == r.get("note")), None)
        q = str(r.get("quote", ""))
        if not note or q not in sentences(note["text"]) or (note["id"], r["tag"], q) in have:
            continue
        due = DUE.search(q)
        out.append({"id": f"{note['id']}:{r['tag']}", "tag": r["tag"], "kind": _kind(q, due.group(1) if due else None),
                    "owner": _owner(note, q), "due": due.group(1) if due else None, "quote": q,
                    "source": note["id"], "date": note["date"], "origin": "model"})
    return out, llm.source_label(reply)
