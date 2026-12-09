"""Launch readiness: risks read from kickoff notes, criteria from sandbox evidence, go or no-go."""

from __future__ import annotations

import json
import re

from . import llm
from .data import PARTNERS

RISKS = {
    "date": ("Fixed or contractual date", r"cannot move|can't move|deadline|contract promises|go-?live|campaign"),
    "idempotency": ("Receiver or client not safe to retry", r"idempoten|duplicate|twice|retr(y|ies)"),
    "security": ("Security or legal review open", r"security review|addendum|legal team|dpa\b|pen ?test"),
    "load": ("Load not proven", r"load test|peak|traffic|times a normal"),
    "custom": ("Partner-specific customization", r"custom|only for them|no other partner|special"),
    "compat": ("Brittle parsing of our contract", r"strict enum|will crash|hard-?coded|will break"),
    "staffing": ("Key person risk", r"leaves|on leave|only (engineer|person)|resign"),
}


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def rules_risks(text: str) -> list[dict]:
    out = []
    for s in sentences(text):
        for key, (title, pattern) in RISKS.items():
            if re.search(pattern, s, re.I):
                out.append({"type": key, "title": title, "quote": s, "found_by": "rules"})
                break
    return out


def model_risks(text: str, visitor: str) -> tuple[list[dict], llm.Reply | None]:
    reply = llm.chat(
        f"List launch risks in these partner notes. Types: {', '.join(RISKS)}. "
        'Answer with JSON only: [{"type": "...", "quote": "exact sentence from the notes"}]',
        text, visitor, max_tokens=220,
    )
    if reply is None:
        return [], None
    out = []
    for m in re.finditer(r"\{[^{}]*\}", reply.text):
        try:
            item = json.loads(m.group(0))
            quote, kind = item["quote"].strip(), item["type"]
        except (ValueError, KeyError, AttributeError):
            continue
        if kind in RISKS and quote in sentences(text):
            out.append({"type": kind, "title": RISKS[kind][0], "quote": quote, "found_by": "model"})
    return out, reply


def read_notes(text: str, use_llm: bool, visitor: str) -> dict:
    risks = rules_risks(text)
    source = "offline rules"
    if use_llm:
        try:
            extra, reply = model_risks(text, visitor)
            source = llm.source_label(reply, used_fallback=reply is not None and not extra)
            # the model can only add caution: it never removes a rule finding
            for r in extra:
                if not any(r["quote"] == k["quote"] or r["type"] == k["type"] for k in risks):
                    risks.append(r)
        except llm.LimitReached:
            source = "offline rules (free model limit reached)"
    return {"risks": risks, "source": source}


def criteria(pid: str, ev: dict) -> list[dict]:
    partner = PARTNERS[pid]
    codes = {r["code"] for r in ev["requests"]}
    hooks = ev.get("webhooks")
    change = ev.get("change")
    risks = ev.get("risks")
    out = []

    def add(name, ok, detail):
        out.append({"name": name, "ok": bool(ok), "detail": detail})

    if "orders:write" in partner["scopes"]:
        add("A signed order was accepted", "created" in codes,
            "seen" if "created" in codes else "no accepted request yet")
        bad = codes & {"signature_mismatch", "stale_timestamp", "replayed_request"}
        add("Forged, stale or replayed requests were refused", len(bad) >= 2,
            f"{len(bad)} of 3 attack cases exercised")
    add("Webhook SLOs met", hooks and hooks["healthy"],
        "not run" if not hooks else ", ".join(s["name"] for s in hooks["slo"] if not s["ok"]) or "all met")
    hit = change and partner["name"] in change["partners_hit"] and not ev.get("versioned")
    add("No unversioned breaking change for this partner", not hit,
        f"pending change breaks {partner['name']}" if hit else "none pending")
    if risks is None:
        add("Kickoff risks read and owned", False, "notes not read")
    else:
        open_ = [r for r in risks if r["quote"] not in ev["owned"]]
        add("Kickoff risks read and owned", not open_, f"{len(open_)} without an owner")
    waiting = [a for a in ev["pending"] if a["partner"] == pid]
    add("No agent action waiting for a human", not waiting, f"{len(waiting)} pending")
    return out


def memo(pid: str, checks: list[dict], use_llm: bool, visitor: str) -> dict:
    name = PARTNERS[pid]["name"]
    failed = [c for c in checks if not c["ok"]]
    verdict = "NO-GO" if failed else "GO"
    plain = f"{verdict} for {name}. {len(checks) - len(failed)} of {len(checks)} launch criteria pass."
    if failed:
        plain += " Open: " + "; ".join(f"{c['name'][0].lower()}{c['name'][1:]} ({c['detail']})" for c in failed) + "."
    else:
        plain += " Launch with webhook and error-rate alerts watched for the first 72 hours."
    source, text = "offline template", plain
    if use_llm:
        try:
            reply = llm.chat(
                "Rewrite for an executive in at most three short sentences. Start with the verdict word. "
                "Add no facts or numbers.", plain, visitor, max_tokens=140,
            )
            if reply:
                words = reply.text.strip()
                numbers_ok = set(re.findall(r"\d+", words)) <= set(re.findall(r"\d+", plain))
                ok = words.upper().lstrip("*# ").startswith(verdict) and numbers_ok and name.split()[0] in words
                if ok:
                    text = words
                source = llm.source_label(reply, used_fallback=not ok)
        except llm.LimitReached:
            source = "offline template (free model limit reached)"
    return {"verdict": verdict, "checks": checks, "memo": text, "source": source}


def notice(change: dict, use_llm: bool, visitor: str) -> dict:
    lines = [f"{c['side']} field {c['field']}: {c['change']}" for c in change["changes"]]
    plain = f"API change notice. {change['verdict'].capitalize()}. " + "; ".join(lines) + ". "
    plain += (change["plan"][2] + ".") if change["breaking"] else "No action is needed on your side."
    source, text = "offline template", plain
    if use_llm:
        try:
            reply = llm.chat(
                "Rewrite as a short, polite notice to API partners. Keep every field name and date exactly. "
                "Add no facts.", plain, visitor, max_tokens=180,
            )
            if reply:
                words = reply.text.strip()
                dates = re.findall(r"\d{4}-\d{2}-\d{2}", plain)
                ok = all(c["field"] in words for c in change["changes"]) and all(d in words for d in dates)
                ok = ok and ("no sooner than" not in plain or "no sooner than" in words)
                ok = ok and set(re.findall(r"\d+", words)) <= set(re.findall(r"\d+", plain))
                if ok:
                    text = words
                source = llm.source_label(reply, used_fallback=not ok)
        except llm.LimitReached:
            source = "offline template (free model limit reached)"
    return {"text": text, "source": source}
