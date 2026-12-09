"""Code decides which threats apply, which are open, and whether the release may ship."""
import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
THREATS: list[dict] = json.loads((DATA / "threats.json").read_text())
STATUSES = ("open", "planned", "verified", "accepted")
MIN_NOTE = 8


def sentences(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text.strip()) if p.strip()]


def _first(patterns: list[str], sents: list[str]) -> str:
    return next((s for s in sents if any(re.search(p, s.lower()) for p in patterns)), "")


def threat_model(text: str) -> list[dict]:
    sents = sentences(text)
    items = []
    for t in THREATS:
        trigger = _first(t["triggers"], sents)
        if not trigger:
            continue
        control = _first(t["controls"], sents)
        items.append({k: t[k] for k in ("id", "title", "stride", "severity", "risk", "mitigation", "pipeline_check")}
                     | {"trigger": trigger, "control": control, "status": "designed" if control else "open", "note": ""})
    return sorted(items, key=lambda i: (i["status"] == "designed", i["severity"] != "high", i["id"]))


def update(item: dict, status: str, note: str) -> None:
    note = note.strip()
    if item["status"] == "designed":
        raise ValueError("the design already states a control for this threat")
    if status not in STATUSES:
        raise ValueError(f"status must be one of {', '.join(STATUSES)}")
    if status != "open" and len(note) < MIN_NOTE:
        raise ValueError({"planned": "name the ticket and owner", "verified": "give the evidence (test run or pull request)",
                          "accepted": "give the reason and who accepted the risk"}[status])
    item["status"], item["note"] = status, note


def gate(items: list[dict]) -> dict:
    high = [i["id"] for i in items if i["severity"] == "high" and i["status"] in ("open", "planned")]
    other = [i["id"] for i in items if i["severity"] != "high" and i["status"] == "open"]
    accepted = [i["id"] for i in items if i["status"] == "accepted"]
    if high:
        return {"decision": "BLOCK", "reason": f"high-severity threats without verified mitigation: {', '.join(high)}"}
    if other:
        return {"decision": "BLOCK", "reason": f"threats with no owner yet: {', '.join(other)}"}
    if accepted:
        return {"decision": "SHIP WITH ACCEPTED RISK", "reason": f"risk accepted for {', '.join(accepted)}"}
    return {"decision": "SHIP", "reason": "every threat is covered by the design, planned or verified"}


def ticket(item: dict, feature: str) -> str:
    return (f"[Security][{item['severity']}] {item['title']}\nFeature: {feature}\n"
            f"Where in the design: \"{item['trigger']}\"\nWhy it matters: {item['risk']}\n"
            f"Fix: {item['mitigation']}\nDone when: {item['pipeline_check']}")


SYSTEM = ("You are a product security engineer doing a threat model. Name ONE more threat that the listed threats miss. "
          "Reply with exactly two lines:\nTHREAT: <one sentence>\nQUOTE: <one sentence copied exactly from the design>")


def draft_prompt(text: str, items: list[dict]) -> tuple[str, str]:
    listed = "\n".join(f"- {i['title']}" for i in items) or "- none"
    return SYSTEM, f"Design:\n{text}\n\nAlready listed:\n{listed}"


def _norm(s: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s.lower()).split())


def check_draft(answer: str, text: str, items: list[dict]) -> tuple[bool, str, dict]:
    """A model-drafted threat counts only if it quotes the design and is not already on the list."""
    threat = re.search(r"THREAT:\s*(.+)", answer)
    quote = re.search(r"QUOTE:\s*(.+)", answer)
    if not threat or not quote:
        return False, "not in the THREAT / QUOTE form", {}
    q = _norm(quote.group(1))
    if len(q.split()) < 4 or q not in _norm(text):
        return False, "the quoted sentence is not in the design", {}
    words = set(_norm(threat.group(1)).split())
    for i in items:
        have = set(_norm(i["title"]).split())
        if len(words & have) >= 0.7 * len(have):
            return False, f"repeats {i['id']}", {}
    return True, "quote found in the design; not already listed", {"threat": threat.group(1).strip(),
                                                                  "quote": quote.group(1).strip().strip('"')}
