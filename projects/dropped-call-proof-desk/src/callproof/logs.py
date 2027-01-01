"""The text evidence: firewall log, Amazon Connect contact records, contact flow log."""

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime

MAX_LINES = 50_000


class LogError(ValueError):
    """The text is shown to the visitor."""


@dataclass
class Refusal:
    t: float
    src: str
    sport: int
    dst: str
    dport: int
    reason: str
    count: int
    line: str


def when(text: object) -> float | None:
    try:
        value = datetime.fromisoformat(str(text).strip())
    except ValueError:
        return None
    return (value if value.tzinfo else value.replace(tzinfo=UTC)).timestamp()


def read_firewall(text: str) -> list[Refusal]:
    """key=value lines that refuse a packet, with src=ip:port or FortiGate-style srcip= srcport=."""
    found = []
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) > MAX_LINES:
        raise LogError(f"The firewall log has more than {MAX_LINES:,} lines. Cut it to the time of the calls.")
    readable = 0
    for line in lines:
        pairs = {k.lower(): v.strip('"') for k, v in re.findall(r'(\w+)=("[^"]*"|\S+)', line)}
        stamp = re.search(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:?\d\d)?", line)
        t = when(stamp[0]) if stamp else when(f"{pairs.get('date', '')}T{pairs.get('time', '')}")
        src, sport = _address(pairs, "src")
        dst, dport = _address(pairs, "dst")
        if t is None or not src or not dst or "action" not in pairs:
            continue
        readable += 1
        if pairs["action"].lower() not in ("deny", "drop", "dropped", "denied", "block", "blocked", "reject", "discard"):
            continue
        count = pairs.get("count", "1")
        found.append(Refusal(t, src, sport, dst, dport, pairs.get("reason") or pairs.get("rule") or "",
                             int(count) if re.fullmatch(r"\d{1,9}", count) else 1, line.strip()))
    if lines and not readable:
        raise LogError("No firewall line could be read. Each line needs a time, action=, src= and dst= "
                       "(or srcip=, srcport=, dstip=, dstport=).")
    return found


def _address(pairs: dict[str, str], side: str) -> tuple[str, int]:
    found = re.fullmatch(r"(\d+\.\d+\.\d+\.\d+)(?::(\d{1,5}))?", pairs.get(f"{side}ip") or pairs.get(side, ""))
    if not found:
        return "", 0
    port = found[2] or pairs.get(f"{side}port", "")
    return found[1], int(port) if re.fullmatch(r"\d{1,5}", port) else 0


def _objects(text: str, what: str) -> list[dict]:
    """A JSON object, an array, or one object a line with anything before its first brace."""
    text = text.strip()
    if not text:
        return []
    try:
        whole = json.loads(text)
        items = whole if isinstance(whole, list) else [whole]
    except (ValueError, RecursionError):
        items = []
        for line in text.splitlines()[:MAX_LINES]:
            start = line.find("{")
            if start >= 0:
                try:
                    items.append(json.loads(line[start:]))
                except (ValueError, RecursionError):
                    continue
    items = [item for item in items if isinstance(item, dict) and isinstance(item.get("ContactId"), str)]
    if not items:
        raise LogError(f"No {what} could be read. It needs JSON with a ContactId, as Amazon Connect writes it.")
    return items


def read_contacts(text: str) -> list[dict]:
    return _objects(text, "contact record")


def read_flow(text: str) -> list[dict]:
    return sorted(_objects(text, "contact flow log line"), key=lambda item: when(item.get("Timestamp")) or 0)


def flow_error(entries: list[dict], contact_id: str) -> dict | None:
    """The last failed block before the flow disconnected this contact."""
    failed = None
    for entry in entries:
        if entry["ContactId"] != contact_id:
            continue
        if entry.get("ContactFlowModuleType") == "Disconnect":
            return failed
        if re.search(r"error|timed? ?out|fail", str(entry.get("Results", "")), re.IGNORECASE):
            failed = entry
        elif entry.get("ContactFlowModuleType") in ("TransferToQueue", "SetQueue", "TransferToFlow"):
            failed = None
    return None
