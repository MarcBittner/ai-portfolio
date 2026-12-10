"""Model-written text: the consumer's alert message and the on-call reconciliation brief.
Code supplies every fact and rejects a draft that states a number it was not given, names
another consumer, or promises an action the product does not take."""
from __future__ import annotations

import re
from datetime import date

from credit_alerts import llm
from credit_alerts.data import CONSUMERS, TYPES

BANNED = re.compile(r"confirmed fraud|is fraudulent|guarantee|we (?:have )?(?:frozen|locked|closed|disputed)"
                    r"|your identity (?:was|has been) stolen", re.I)
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def dollars(cents: int) -> str:
    return f"${cents / 100:,.2f}".replace(".00", "")


def _when(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"


def facts(alert: dict) -> dict:
    f = {"first_name": CONSUMERS[alert["consumer"]].split()[0], "what": TYPES[alert["type"]],
         "subject": alert["subject"], "reported": _when(alert["reported_on"]), "bureaus": len(alert["sources"])}
    if alert.get("amount_cents"):
        f["amount"] = dollars(alert["amount_cents"])
    if alert.get("score_delta") is not None:
        f["points"] = abs(alert["score_delta"])
        f["direction"] = "down" if alert["score_delta"] < 0 else "up"
    return f


def template(f: dict) -> str:
    detail = f" for {f['amount']}" if "amount" in f else ""
    if "points" in f:
        head = f"Hi {f['first_name']}, your credit score went {f['direction']} {f['points']} points, reported {f['reported']}."
    else:
        head = f"Hi {f['first_name']}, we saw a {f['what']}: {f['subject']}{detail}, reported {f['reported']}."
    return head + " If you do not recognise this, open the app to review it and see your options."


def _allowed_numbers(f: dict) -> set[str]:
    raw = " ".join(str(v) for v in f.values())
    toks = {t.replace(",", "") for t in NUM.findall(raw)}
    toks |= {t.split(".")[0] for t in toks}
    return toks


def check_notice(text: str, alert: dict) -> list[str]:
    f = facts(alert)
    errs = []
    if len(text) > 500:
        errs.append("too long")
    if BANNED.search(text):
        errs.append(f"promises or claims something the product does not do: '{BANNED.search(text).group(0)}'")
    ok = _allowed_numbers(f)
    bad = [t for t in NUM.findall(text) if t.replace(",", "").rstrip(".") not in ok
           and t.replace(",", "").split(".")[0] not in ok]
    if bad:
        errs.append(f"states numbers it was not given: {', '.join(bad)}")
    others = [n.split()[0] for c, n in CONSUMERS.items() if c != alert["consumer"]]
    named = [n for n in others if re.search(rf"\b{n}\b", text)]
    if named:
        errs.append(f"names another consumer: {', '.join(named)}")
    if "points" not in f and f["subject"].split()[0].lower().strip(",") not in text.lower():
        errs.append("does not say what was reported")
    return errs


SYSTEM_NOTICE = ("Write a short in-app alert to a consumer in plain words, at most two sentences. Use only the "
                 "facts given. Do not say it is fraud, do not promise any action, and end by telling them to "
                 "open the app to review it if they do not recognise it.")


def draft_notice(alert: dict, visitor: str = "") -> dict:
    f = facts(alert)
    fallback = template(f)
    out = llm.chat(SYSTEM_NOTICE, "Facts: " + "; ".join(f"{k}={v}" for k, v in f.items() if k != "bureaus"),
                   fallback, visitor, max_tokens=90)
    errs = check_notice(out["text"], alert) if out["tier"] != "offline" else []
    if errs:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (model draft rejected)",
                "rejected": {"text": out["text"], "errors": errs}, "facts": f}
    return {**out, "facts": f, "rejected": None}


def brief_facts(rep: dict) -> dict:
    d = rep["by_disposition"]
    failed = [c["id"] for c in rep["checks"] if not c["ok"]]
    return {"deliveries": rep["deliveries"], "distinct_events": rep["distinct_events"], "alerts": rep["alerts"],
            "notifications": rep["notifications"], "merged": d["merged"], "redelivered": d["redelivery"],
            "held": d["held"], "suppressed": d["suppressed"], "failed_checks": failed}


def brief_template(b: dict) -> str:
    s = (f"{b['deliveries']} deliveries carried {b['distinct_events']} distinct events and produced "
         f"{b['alerts']} alerts and {b['notifications']} notifications; {b['merged']} were the same fact from "
         f"another bureau, {b['redelivered']} were retries, {b['suppressed']} were under threshold and "
         f"{b['held']} are held for review.")
    if b["failed_checks"]:
        return s + f" Failed checks: {', '.join(b['failed_checks'])}; stop sending and fix before the next run."
    return s + " Every check passed."


def check_brief(text: str, b: dict) -> list[str]:
    ok = {str(v) for v in b.values() if isinstance(v, int)}
    bad = [t for t in NUM.findall(text) if t.replace(",", "") not in ok]
    errs = [f"states numbers not in the report: {', '.join(bad)}"] if bad else []
    if b["failed_checks"] and not re.search(r"fail|double|twice|duplicate", text, re.I):
        errs.append("does not say a check failed")
    if not b["failed_checks"] and re.search(r"\bfail", text, re.I):
        errs.append("says something failed when every check passed")
    return errs


SYSTEM_BRIEF = ("Write two sentences for the on-call engineer summarising this alert pipeline run. Use only the "
                "numbers given. If failed_checks is not empty, say which and that sending must stop.")


def draft_brief(rep: dict, visitor: str = "") -> dict:
    b = brief_facts(rep)
    fallback = brief_template(b)
    out = llm.chat(SYSTEM_BRIEF, "; ".join(f"{k}={v}" for k, v in b.items()), fallback, visitor, max_tokens=110)
    errs = check_brief(out["text"], b) if out["tier"] != "offline" else []
    if errs:
        return {"text": fallback, "tier": "offline", "label": "deterministic template (model draft rejected)",
                "rejected": {"text": out["text"], "errors": errs}, "facts": b}
    return {**out, "facts": b, "rejected": None}
