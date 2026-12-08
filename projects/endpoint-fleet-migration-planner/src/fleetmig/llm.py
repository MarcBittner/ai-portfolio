"""Model calls through the shared LLM gateway. The model drafts and explains; code checks every reply."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from . import diagnose as dg
from . import osq

TIMEOUT = 60
SYS_NOTE = ("You are a client platform engineer writing a two-sentence note for the device owner's helpdesk ticket. "
            "State what is wrong and the next step, using only the facts. Do not add numbers that are not in the facts.")
SYS_PICK = "You diagnose an endpoint that is not reporting. Reply with exactly one cause id from the list and nothing else."
SYS_SQL = ("You write one osquery SQL query for a Fleet policy. A policy passes when the query returns a row. "
           "The query must return a row when the device is COMPLIANT, and no row when it violates the rule. "
           "Example for 'screen lock must be on': SELECT 1 FROM screenlock WHERE enabled = 1; "
           "Reply with only the query, one line, starting with SELECT. Use only the tables listed.")


@dataclass
class Out:
    text: str
    tier: str
    label: str
    grounded: bool


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def grounded(reply: str, facts: str) -> bool:
    return bool(reply.strip()) and len(reply) <= 500 and numbers(reply) <= numbers(facts)


def _call(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    url = os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions"
    req = urllib.request.Request(
        url, data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                              "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
        body = json.loads(resp.read())
    return (body["choices"][0]["message"]["content"].strip(), str(body.get("x_tier", "")), str(body.get("x_label", "")))


def _error_info(exc: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(exc.read()).get("error", {})
    except (ValueError, AttributeError, OSError):
        return {}


def _gateway(system: str, prompt: str, visitor: str, max_tokens: int) -> tuple[str, str, str]:
    try:
        return _call(system, prompt, visitor, max_tokens)
    except urllib.error.HTTPError as exc:
        info = _error_info(exc)
        if exc.code == 429 and info.get("limit") == "busy" and info.get("retryable"):
            time.sleep(min(float(info.get("retry_after", 5)), 10))
            try:
                return _call(system, prompt, visitor, max_tokens)
            except urllib.error.HTTPError as again:
                again.limit = _error_info(again).get("limit", "")  # type: ignore[attr-defined]
                raise
        exc.limit = info.get("limit", "")  # type: ignore[attr-defined]
        raise


def _failure(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError) and exc.code == 429:
        return "model busy right now" if getattr(exc, "limit", "") == "busy" else "gateway visitor limit reached for now"
    return "gateway unreachable"


ERRORS = (urllib.error.URLError, TimeoutError, ValueError, KeyError, OSError)


def narrate(facts: str, template: str, visitor: str = "") -> Out:
    if not os.environ.get("LLM_GATEWAY_URL"):
        return Out(template, "offline", "deterministic template (no gateway configured)", True)
    try:
        text, tier, label = _gateway(SYS_NOTE, f"Facts: {facts}", visitor, 80)
    except ERRORS as exc:
        return Out(template, "offline", f"{_failure(exc)}: deterministic template", True)
    if tier == "offline" or not text:
        return Out(template, "offline", label or "gateway offline tier: deterministic template", True)
    if not grounded(text, facts):
        return Out(template, tier, f"{label}: reply rejected (stated a number not in the facts), template shown", False)
    return Out(text, tier, label, True)


def note_for(d: dict, diag: dict, visitor: str = "") -> Out:
    facts = f"device {d['id']} ({d['os']}), cause: {diag['meaning']}, next step: {diag['action']}"
    template = f"{d['id']} ({d['os']}): {diag['meaning']}. Next step: {diag['action']}. Owner: {diag['owner']}."
    return narrate(facts, template, visitor)


def opinion(d: dict, diag: dict, visitor: str = "") -> dict:
    """The model picks a cause from the closed list; code checks it is on the list and compares with the rules."""
    ids = list(dg.CAUSES)
    base = {"cause": None, "code_cause": diag["cause"], "tier": "offline", "label": "", "status": "offline"}
    if not os.environ.get("LLM_GATEWAY_URL"):
        return {**base, "label": "no gateway configured: the rule diagnosis above is the answer"}
    prompt = ("Log lines:\n- " + "\n- ".join(d["log"]) + f"\nlast_seen_h={d['last_seen_h']} results_age_h={d['results_age_h']} "
              f"enrolled={d['fleet_enrolled']} in_inventory={d['in_inventory']}\nCause ids:\n"
              + "\n".join(f"{c}: {m}" for c, m in dg.CAUSES.items()) + "\nCause id:")
    try:
        text, tier, label = _gateway(SYS_PICK, prompt, visitor, 8)
    except ERRORS as exc:
        return {**base, "label": f"{_failure(exc)}: the rule diagnosis above is the answer"}
    base.update(tier=tier, label=label)
    if tier == "offline" or not text:
        return {**base, "label": label or "gateway offline tier: the rule diagnosis above is the answer"}
    norm = text.lower().replace("-", "_").replace(" ", "_")
    pick = next((c for c in sorted(ids, key=len, reverse=True) if c in norm), None)
    if pick is None:
        return {**base, "status": "rejected", "reason": f"`{text[:40]}` is not one of the {len(ids)} cause ids"}
    return {**base, "cause": pick, "status": "agrees" if pick == diag["cause"] else "differs",
            "reason": "" if pick == diag["cause"] else "a valid cause, but the log lines above do not support it"}


TEMPLATES = {
    "disk": {"windows": "SELECT 1 FROM bitlocker_info WHERE protection_status = 1;",
             "macos": "SELECT 1 FROM disk_encryption WHERE encrypted = 1;", "linux": "SELECT 1 FROM disk_encryption WHERE encrypted = 1;"},
    "agent": {p: "SELECT 1 FROM osquery_info WHERE version >= '1.30';" for p in osq.PLATFORMS},
    "os": {p: "SELECT 1 FROM os_version WHERE version >= '14.0';" for p in osq.PLATFORMS},
}


def template_sql(request: str, platform: str) -> str:
    r = request.lower()
    key = "disk" if ("encrypt" in r or "bitlocker" in r or "filevault" in r) else ("agent" if "agent" in r or "osquery" in r else "os")
    return TEMPLATES[key]["macos" if platform == "all" else platform]


def tables_for(platform: str) -> str:
    plats = osq.PLATFORMS if platform == "all" else (platform,)
    return "\n".join(f"{t}({i['cols']})" for t, i in osq.TABLES.items() if all(p in i["platforms"] for p in plats))


def draft_policy(request: str, platform: str, visitor: str = "") -> dict:
    """The model proposes SQL; the linter and the dry run decide. A model reply that fails lint is shown as rejected."""
    plats = list(osq.PLATFORMS) if platform == "all" else [platform]
    fallback = template_sql(request, platform)
    out = {"request": request, "platform": platform, "tier": "offline", "label": "", "source": "template", "sql": fallback}
    if not os.environ.get("LLM_GATEWAY_URL"):
        out["label"] = "no gateway configured: template query"
    else:
        prompt = f"Platform: {platform}\nTables:\n{tables_for(platform)}\nRequest: {request}\nQuery:"
        try:
            text, tier, label = _gateway(SYS_SQL, prompt, visitor, 90)
        except ERRORS as exc:
            out["label"] = f"{_failure(exc)}: template query"
        else:
            out.update(tier=tier, label=label)
            m = re.search(r"select\b[^;`]*", text, re.I | re.S)
            if tier == "offline" or not m:
                out["label"] = label or "gateway offline tier: template query"
            else:
                out["model_sql"] = " ".join(m.group(0).split()) + ";"
                if osq.lint({"query": out["model_sql"], "platforms": plats, "interval": 3600, "resolution": "x"})["ok"]:
                    out.update(sql=out["model_sql"], source="model")
                else:
                    out["source"] = "template"
                    out["label"] = f"{label}: model query failed lint, template shown"
    out["lint"] = osq.lint({"name": "draft", "query": out["sql"], "platforms": plats, "interval": 3600, "resolution": "Ask IT."})
    return out
