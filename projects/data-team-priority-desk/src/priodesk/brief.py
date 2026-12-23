"""The Monday note to leadership. The model sees account codes and totals only, and code checks the reply."""
import json
import os
import re
import urllib.request

SYSTEM = ("Write a short note to company leaders about customer accounts at risk before renewal. "
          "One line per account: the account code exactly as given, how far learners dropped, days to renewal, "
          "and the next step given. Use only the facts given. Under 70 words.")
SENT = ("account_id", "segment", "annual_value_usd", "days_to_renewal", "usage_drop_pct", "open_tickets")


def next_step(r: dict) -> str:
    if r["open_tickets"] >= 5:
        return "clear the open tickets on one call"
    return "call their training lead about the drop"


def payload(rows: list[dict]) -> str:
    return "\n".join(f"{r['account_id']}: {r['segment']}, ${r['annual_value_usd']:,} a year, renews in "
                     f"{r['days_to_renewal']} days, active learners down {r['usage_drop_pct']}%, "
                     f"{r['open_tickets']} open tickets, next step: {next_step(r)}" for r in ({k: x[k] for k in SENT} for x in rows))


def problem(text: str, codes: list[str], facts: str) -> str:
    found = set(re.findall(r"A-\d{3}", text))
    if set(codes) - found:
        return f"model draft left out {', '.join(sorted(set(codes) - found))}"
    if found - set(codes):
        return "model draft named an account it was not given"
    money = {m.rstrip(",.") for m in re.findall(r"\$[\d,.]+", text)}
    if money - {m.rstrip(",.") for m in re.findall(r"\$[\d,.]+", facts)}:
        return "model draft used a money figure that was not given"
    return ""


def template(rows: list[dict]) -> str:
    total = sum(r["annual_value_usd"] for r in rows)
    lines = [f"- {r['account_id']}: active learners down {r['usage_drop_pct']}%, renews in {r['days_to_renewal']} days, "
             f"${r['annual_value_usd']:,}. Next: {next_step(r)}." for r in rows]
    return f"${total:,} of yearly revenue is slipping before renewal.\n" + "\n".join(lines)


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    req = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 150}).encode(),
        headers={"content-type": "application/json", "x-visitor-id": visitor, "user-agent": "data-team-priority-desk"})
    with urllib.request.urlopen(req, timeout=30) as r:
        d = json.load(r)
    if d.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return d["choices"][0]["message"]["content"].strip(), d.get("x_label") or d.get("x_tier") or "language model"


def write(rows: list[dict], visitor: str = "", chat=gateway) -> dict:
    top = sorted((r for r in rows if r["risk"] == "act now"), key=lambda r: -r["annual_value_usd"])[:3]
    facts = payload(top)
    codes = [r["account_id"] for r in top]
    text, source, note = "", "", "model unavailable"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, source = chat(SYSTEM, facts, visitor)
            note = problem(text, codes, facts)
        except (OSError, RuntimeError, KeyError, ValueError):
            note = "model unavailable"
    if note:
        text, source = template(top), "Fixed template (no model)"
        note = note[0].upper() + note[1:]
    else:
        note = "Every account is named, none added, no new money figures"
    names = {r["account_id"]: r["account_name"] for r in top}
    shown = re.sub(r"A-\d{3}", lambda m: f"{names.get(m[0], m[0])} ({m[0]})", text)
    return {"text": shown, "source": source, "checked": note, "sent_to_model": facts}
