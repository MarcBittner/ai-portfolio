"""Ticket classifier: text plus pasted log lines, no model. A text-only keyword router is the control."""

import re
from datetime import datetime

from .data import INCIDENTS

TEXT = {
    "sample_rate_missing": r"empty|blank|no words|nothing comes back|no transcript",
    "sample_rate_mismatch": r"garbled|gibberish|sped up|chipmunk|robot|nonsense",
    "language_mismatch": r"spanish|french|german|wrong language|language detection|accent",
    "keepalive_missing": r"\bdie|drops?\b|disconnect|timeout|cuts? off|closes",
    "latency_config": r"slow|\blate\b|laggy|\blag\b|delay|latency",
    "model_retired": r"retired|deprecated|\b410\b|sunset",
    "scope_missing": r"\b403\b|forbidden|access denied|not authori[sz]ed|permission",
    "concurrency_limit": r"\b429\b|too many|rate limit|concurren",
    "billing": r"invoice|overage|charged|billed|refund|credit",
    "security": r"leaked|exposed|public repo|committed|compromised|revoke",
    "feature_request": r"would be great|feature request|roadmap|can you add",
}
LOG = {
    "sample_rate_missing": r"sample_rate=unset|empty transcript",
    "sample_rate_mismatch": r"declared sample_rate|confidence=0\.[0-3]",
    "keepalive_missing": r"close code=1011|idle timeout",
    "latency_config": r"first_word_ms=\d{4}",
    "model_retired": r"model_retired|\b410\b",
    "scope_missing": r"\b403\b|scope required",
    "concurrency_limit": r"\b429\b|concurrency limit",
    "security": r"key found in public",
}
INCIDENT_TEXT = r"\bdown\b|outage|degraded|unavailable|\b50[23]\b"
TEXT_ONLY_ORDER = ("security", "billing", "incident", "feature_request", "scope_missing", "concurrency_limit",
                   "model_retired", "latency_config", "keepalive_missing", "sample_rate_mismatch",
                   "language_mismatch", "sample_rate_missing")
TEXT_PW, LOG_PW = 2, 3


def _language_log(lines: list[str]) -> bool:
    for ln in lines:
        m = re.search(r"detected_language=(\w+)\s+requested=(\w+)", ln)
        if m and m.group(1) != m.group(2):
            return True
        m = re.search(r"\blanguage=(\w+)\s+detected_language=(\w+)", ln)
        if m and m.group(1) != m.group(2):
            return True
    return False


def _parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%MZ")


def in_incident(ts: str, region: str) -> str | None:
    for inc in INCIDENTS:
        if inc["region"] == region and _parse(inc["start"]) <= _parse(ts) <= _parse(inc["end"]):
            return inc["id"]
    return None


def classify(ticket: dict) -> dict:
    text, log = ticket["text"].lower(), "\n".join(ticket["log"]).lower()
    scores: dict[str, int] = {}
    signals: dict[str, list[str]] = {}

    def add(cat: str, pts: int, why: str):
        scores[cat] = scores.get(cat, 0) + pts
        signals.setdefault(cat, []).append(why)

    for cat, rx in TEXT.items():
        if (m := re.search(rx, text)):
            add(cat, TEXT_PW, f"ticket text: \"{m.group(0).strip()}\"")
    for cat, rx in LOG.items():
        if (m := re.search(rx, log)):
            add(cat, LOG_PW, f"log: \"{m.group(0)}\"")
    if _language_log(ticket["log"]):
        add("language_mismatch", LOG_PW, "log: detected language differs from the requested one")
    if re.search(INCIDENT_TEXT, text):
        add("incident", TEXT_PW, "ticket text mentions an outage")
    inc = in_incident(ticket["ts"], ticket["region"])
    fives = len(re.findall(r"\b50[0-9]\b", log))
    if inc and fives >= 2:
        add("incident", 2 * LOG_PW, f"{fives} 5xx lines inside {inc} for the same region")
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    if not ranked or ranked[0][1] < TEXT_PW or (len(ranked) > 1 and ranked[0][1] - ranked[1][1] < 1):
        return {"category": "unknown", "score": ranked[0][1] if ranked else 0, "signals": [], "scores": scores}
    cat = ranked[0][0]
    return {"category": cat, "score": ranked[0][1], "signals": signals[cat], "scores": scores}


def text_only(ticket: dict) -> str:
    text = ticket["text"].lower()
    for cat in TEXT_ONLY_ORDER:
        rx = INCIDENT_TEXT if cat == "incident" else TEXT[cat]
        if re.search(rx, text):
            return cat
    return "unknown"
