"""Root-cause triage: the model picks the drift item that explains the logs; code checks it."""

import json
import re

from . import llm

SYSTEM = (
    "You are an on-call platform engineer. DRIFT lists settings that were changed by hand. "
    "LOGS lists what the service reported. Pick the one drift item that best explains the logs. "
    'Reply with JSON only: {"cause":"D<n>","logs":["L<n>"],"why":"one sentence, under 30 words"}'
)
WORDS = {
    "memory": ("oomkilled", "out of memory", "memory"),
    "replicas": ("unavailable", "queue depth", "saturated", "no healthy"),
    "image": ("traceback", "migration", "schema", "exception"),
    "type": ("external address", "internet", "unknown source"),
    "public": ("external address", "internet", "unknown source"),
    "backup": ("backup", "snapshot", "restore"),
    "retention": ("backup", "snapshot", "restore"),
    "probe": ("probe", "readiness", "502"),
    "source_ranges": ("external address", "unknown source", "ssh"),
    "disk": ("disk", "no space"),
    "node": ("pending", "insufficient", "unschedulable"),
    "encrypt": ("plaintext", "unencrypted"),
    "ssl": ("plaintext", "unencrypted"),
}


def short(value):
    text = json.dumps(value)
    return text if len(text) <= 60 else text[:57] + "..."


def build_prompt(found, logs):
    drift = "\n".join(
        f"{f['id']} {f['address'].split('.')[-2]}.{f['address'].split('.')[-1]} {f['path'][-60:]}: "
        f"code={short(f['code'])} live={short(f['live'])}" for f in found[:8])
    lines = "\n".join(f"L{i} {line[:140]}" for i, line in enumerate(logs[:8], 1))
    return f"DRIFT\n{drift}\nLOGS\n{lines}"


def keyword_pick(found, logs):
    """The non-AI baseline, also used when no model answers."""
    text = " ".join(logs).lower()

    def score(f):
        return sum(text.count(word) for key, words in WORDS.items() if key in f["path"]
                   for word in words)

    return max(found, key=score)["id"] if found else None


def parse(reply, found, logs):
    """Accept a model reply only if every id it cites exists."""
    match = re.search(r"\{.*\}", reply or "", re.S)
    if not match:
        return None, "reply was not JSON"
    try:
        data = json.loads(match.group(0))
        cause, cited, why = data["cause"], data.get("logs", []), data["why"]
    except (ValueError, KeyError, TypeError):
        return None, "reply JSON lacked cause or why"
    if cause not in {f["id"] for f in found[:8]}:
        return None, f"cited drift item {cause!r} does not exist"
    known = {f"L{i}" for i in range(1, len(logs[:8]) + 1)}
    if not isinstance(cited, list) or any(c not in known for c in cited):
        return None, "cited a log line that does not exist"
    return {"cause": cause, "logs": cited, "why": str(why)[:300]}, None


def triage(found, logs, visitor="", chat=llm.chat, **options):
    if not found or not logs:
        return None
    reply, tier, label = chat(SYSTEM, build_prompt(found, logs), visitor=visitor, **options)
    answer, rejected = parse(reply, found, logs) if reply else (None, None)
    if answer:
        return {**answer, "source": "model", "tier": tier, "label": label}
    note = f"model answer rejected: {rejected}" if rejected else label
    return {"cause": keyword_pick(found, logs), "logs": [], "source": "rules", "tier": "offline",
            "label": note,
            "why": "Picked by keyword match between the log lines and the changed setting."}
