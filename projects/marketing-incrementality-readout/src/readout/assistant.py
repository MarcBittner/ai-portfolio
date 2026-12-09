"""Model-backed parts. The model proposes; code checks, and owns every number."""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

TIMEOUT = 75
BUSY_RETRIES = 3
METHODS = ("geo_holdout", "mmm", "before_after")
NUM = re.compile(r"\d[\d,]*\.?\d*")


def chat(system: str, user: str, max_tokens: int, visitor: str = "") -> dict:
    base = os.environ.get("LLM_GATEWAY_URL")
    if not base:
        return {"ok": False, "text": "", "tier": "none", "label": "", "why": "no gateway configured"}
    req = urllib.request.Request(
        base.rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system},
                                      {"role": "user", "content": user}],
                         "max_tokens": max_tokens}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor},
    )
    body = None
    for attempt in range(BUSY_RETRIES):
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - operator-set URL
                body = json.loads(resp.read())
            break
        except urllib.error.HTTPError as exc:
            err = _error_body(exc)
            if exc.code == 429 and attempt < BUSY_RETRIES - 1 and err.get("retryable"):
                time.sleep(min(12.0, float(err.get("retry_after", 10))))
                continue
            why = f"gateway answered {exc.code}"
            if exc.code == 429:
                why = "model busy right now" if err.get("limit") == "busy" else "free model quota used up for now"
            return {"ok": False, "text": "", "tier": f"http{exc.code}", "label": "", "why": why}
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            return {"ok": False, "text": "", "tier": "unreachable", "label": "", "why": "gateway unreachable or too slow"}
    if body is None:
        return {"ok": False, "text": "", "tier": "unreachable", "label": "", "why": "gateway unreachable or too slow"}
    tier = str(body.get("x_tier", ""))
    return {"ok": tier != "offline", "text": body["choices"][0]["message"]["content"].strip(), "tier": tier,
            "label": str(body.get("x_label", "")), "why": "offline tier answered" if tier == "offline" else ""}


def _error_body(exc: urllib.error.HTTPError) -> dict:
    try:
        return json.loads(exc.read()).get("error", {})
    except (ValueError, OSError, AttributeError):
        return {}


def join_decimals(text: str) -> str:
    # The small CPU model writes "3. 9%".
    return re.sub(r"(\d)\. (\d+(?=%|[.,)]|$| chance| per))", r"\1.\2", text)


def numbers(text: str) -> list[float]:
    out = []
    for m in NUM.findall(text):
        try:
            out.append(float(m.replace(",", "").rstrip(".")))
        except ValueError:
            continue
    return out


def unsupported(reply: str, facts: str) -> list[float]:
    allowed = numbers(facts)
    bad = []
    for n in numbers(reply):
        if not any(abs(n - a) <= max(0.06, 0.03 * abs(a)) or abs(n - a * 1000) <= 0.03 * abs(a * 1000)
                   or abs(n * 1000 - a) <= 0.03 * abs(a) for a in allowed):
            bad.append(n)
    return bad


def money(x: float) -> str:
    return f"${abs(x):,.0f}" if x >= 0 else f"-${abs(x):,.0f}"


def geo_facts(r: dict, platform_roas: float, channel: str) -> str:
    return "\n".join([
        f"Channel: {channel}",
        f"Revenue lift in test regions vs held-out regions: {r['lift']:.1%} (range {r['lift_ci'][0]:.1%} to {r['lift_ci'][1]:.1%})",
        f"Chance of seeing this by luck alone: {r['p_value']:.3f}",
        f"Extra revenue: {money(r['incremental_revenue'])} for {money(r['spend'])} spent",
        f"Return per $1 spent: {r['iroas']:.2f} (range {r['iroas_ci'][0]:.2f} to {r['iroas_ci'][1]:.2f})",
        f"Ad platform's own claim: {platform_roas:.1f} per $1",
        f"Smallest lift this test could detect: {r['mde']:.1%}",
        f"Finding: {r['verdict_text']}",
    ])


def mmm_facts(r: dict) -> str:
    lines = [f"Reallocation (same total budget) adds about {money(r['gain_weekly'])} revenue per week "
             f"(range {money(r['gain_ci'][0])} to {money(r['gain_ci'][1])})"]
    for c in r["channels"]:
        lines.append(f"{c['label']}: weekly spend {money(c['weekly_spend'])}, next-dollar return {c['mroas']:.2f} "
                     f"(range {c['mroas_ci'][0]:.2f} to {c['mroas_ci'][1]:.2f}), suggested spend {money(c['plan_spend'])}")
    return "\n".join(lines)


READOUT_SYSTEM = ("You write for a marketing VP who is not a statistician. Using ONLY the facts given, "
                  "write three short sentences: what happened, how sure we are, what to do next. "
                  "Copy numbers exactly as written and add no other number. Never say which number is larger "
                  "or smaller than another; for what to do next, restate the Finding line (or the reallocation line) in your own words.")


def template_readout(r: dict, platform_roas: float, channel: str) -> str:
    return (f"{channel.capitalize()}: test regions sold {r['lift']:.1%} more than held-out regions "
            f"(plausible range {r['lift_ci'][0]:.1%} to {r['lift_ci'][1]:.1%}), worth {money(r['incremental_revenue'])} "
            f"on {money(r['spend'])} spent, or {r['iroas']:.2f} per $1 against the platform's claimed {platform_roas:.1f}. "
            f"{r['verdict_text']}")


def template_mmm(r: dict) -> str:
    best = max(r["channels"], key=lambda c: c["mroas"])
    worst = min(r["channels"], key=lambda c: c["mroas"])
    return (f"The next dollar earns most in {best['label']} ({best['mroas']:.2f}) and least in {worst['label']} "
            f"({worst['mroas']:.2f}). Moving budget at a fixed total adds about {money(r['gain_weekly'])} a week "
            f"(range {money(r['gain_ci'][0])} to {money(r['gain_ci'][1])}).")


def wrong_direction(text: str, best: str, worst: str) -> bool:
    """True when a reallocation sentence takes money from the best channel or gives it to the worst."""
    t = text.lower()
    b, w = re.escape(best.lower()), re.escape(worst.lower())
    if re.search(rf"\b(from|cut|reduce|decrease|less)\s+(\w+\s+){{0,2}}{b}", t):
        return True
    return bool(re.search(rf"\b(to|into|toward|increase|more)\s+(\w+\s+){{0,2}}{w}", t))


SCALE_UP = re.compile(
    r"\b(?:(?:allocat|invest|spend)\w*\s+(?:\w+\s+){0,2}?(?:more|additional|extra|further)"
    r"|(?:more|additional|extra|further)\s+(?:resources|budget|money|spend|spending|investment|funds|funding)"
    r"|(?:increas|boost|rais|expand|grow|doubl|scal|ramp)(?:e|es|ed|ing|s)?\s+(?:up\s+)?(?:\w+\s+){0,3}?"
    r"(?:budget|spend|spending|investment|allocation|campaign|ads|advertising)"
    r"|scal(?:e|ing)\s+(?:it\s+)?up|(?:keep|continue)\s+(?:investing|spending))\b", re.IGNORECASE)


def overrules_verdict(text: str, verdict: str) -> bool:
    return verdict != "pays_back" and bool(SCALE_UP.search(text))


def readout(facts: str, fallback: str, visitor: str = "", direction: tuple[str, str] | None = None,
            verdict: str | None = None) -> dict:
    ans = chat(READOUT_SYSTEM, facts, 110, visitor)
    if not ans["ok"]:
        return {"text": fallback, "source": "template", "tier": ans["tier"], "label": ans["label"], "note": ans["why"]}
    ans["text"] = join_decimals(ans["text"])
    bad = unsupported(ans["text"], facts)
    if not bad and direction and wrong_direction(ans["text"], *direction):
        return {"text": fallback, "source": "template", "tier": ans["tier"], "label": ans["label"],
                "note": "model draft rejected: it moved money the wrong way",
                "rejected_draft": ans["text"], "rejected_numbers": [], "rejected_reason": "wrong direction"}
    if not bad and verdict and overrules_verdict(ans["text"], verdict):
        return {"text": fallback, "source": "template", "tier": ans["tier"], "label": ans["label"],
                "note": "model draft rejected: it advised more spend than the finding supports",
                "rejected_draft": ans["text"], "rejected_numbers": [], "rejected_reason": "contradicts the finding"}
    if bad:
        return {"text": fallback, "source": "template", "tier": ans["tier"], "label": ans["label"],
                "note": "model draft rejected: it cited numbers not in the analysis",
                "rejected_draft": ans["text"], "rejected_numbers": bad}
    return {"text": ans["text"], "source": "model", "tier": ans["tier"], "label": ans["label"], "note": ""}


DESIGN_SYSTEM = ("Pick the right method for a marketing measurement question. Options: geo_holdout (did one channel "
                 "cause extra sales), mmm (how to split budget across channels), before_after (compare time periods). "
                 "Reply with exactly one option name.")

RULES = (
    ("before_after", r"\b(last month|last quarter|since we|before and after|before/after|after we (ran|launched))\b"),
    ("mmm", r"\b(move|shift|reallocate|allocate|split|budget|mix|across channels|where should)\b"),
    ("geo_holdout", r"\b(did|does|drive|driving|lift|incremental|worth|work|working|test)\b"),
)
PLANS = {
    "geo_holdout": "Hold out matched regions, run the channel in the rest, compare revenue change against the held-out regions.",
    "mmm": "Fit a marketing-mix model on two years of weekly spend and revenue, then read the next-dollar return per channel.",
    "before_after": "A before/after comparison has no control group, so seasonality and other launches are mixed into the answer.",
}
CAVEATS = {
    "before_after": "Code flag: not decision-grade. Re-run it as a geo holdout if the channel can be switched off in some regions.",
}


def rules_method(question: str) -> str:
    q = question.lower()
    for method, pat in RULES:
        if re.search(pat, q):
            return method
    return "geo_holdout"


def design(question: str, visitor: str = "") -> dict:
    rule = rules_method(question)
    ans = chat(DESIGN_SYSTEM, question, 8, visitor)
    picks = {m for m in METHODS if m in ans["text"].lower()} if ans["ok"] else set()
    model = next(iter(picks)) if len(picks) == 1 else None
    if model:
        final, source = model, "model"
    else:
        final, source = rule, "rules"
    note = ans["why"] if not ans["ok"] else ("" if model else "model reply was not a valid option; rules decided")
    return {"method": final, "source": source, "rules_pick": rule, "model_pick": model, "tier": ans["tier"],
            "label": ans["label"], "note": note, "plan": PLANS[final], "caveat": CAVEATS.get(final, ""),
            "needs_power_check": final == "geo_holdout"}
