"""The Monday note. Code writes the headline numbers; a model may write the asks, and code checks them."""
import http.client
import json
import os
import re
import urllib.request

SYSTEM = ("You write the action part of a Monday note from a vulnerability management director to engineering "
          "leads. Use only the facts given. Name every ticket listed under reopen. Say what each team must do. "
          "Never say an item is fixed, resolved or remediated. Give no percentages. Invent no numbers, dates, "
          "tickets or names. Plain text, under 150 words.")
NAMED = 8


def facts(result: dict) -> dict:
    rows = result["findings"]

    def pick(test) -> list[dict]:
        return [{"ticket": r["ticket"], "asset": r["asset"], "team": r["team"], "days_past_due": r["days_over"],
                 "why": r["why"], "do": r["action"]} for r in rows if test(r)][:NAMED]

    def more(test) -> int:
        return max(0, sum(map(test, rows)) - NAMED)

    return {
        "reopen_not_listed": more(lambda r: r["verdict"] == "still_there"),
        "exceptions_not_listed": more(lambda r: r["verdict"] == "bad_exception"),
        "past_due_not_listed": more(lambda r: r["verdict"] == "open" and r["outcome"] == "overdue"),
        "reopen": pick(lambda r: r["verdict"] == "still_there"),
        "exceptions_that_do_not_hold": pick(lambda r: r["verdict"] == "bad_exception"),
        "open_past_due": pick(lambda r: r["verdict"] == "open" and r["outcome"] == "overdue"),
        "closed_without_proof": [r["ticket"] for r in rows if r["verdict"] == "no_proof"],
        "proof_to_order": [{"do": p["action"], "tickets": p["tickets"]} for p in result["plan"][:NAMED]],
    }


def headline(result: dict) -> str:
    proven, reported = result["proven"], result["reported"]
    what = "findings" if result["scope"] == "all" else "Critical and KEV findings"
    if proven["pct"] is None:
        return f"As of {result['as_of']}: no {what} are closed or past due yet."
    tracker = "has no figure" if reported["pct"] is None else f"says {reported['pct']}%"
    return (f"As of {result['as_of']}: on-time remediation of {what} is {proven['pct']}% on evidence "
            f"({proven['met']} of {proven['total']}). The ticket tracker {tracker}.")


def template(f: dict) -> str:
    out = []
    for title, key, rest in (("Reopen", "reopen", "reopen_not_listed"),
                             ("Exceptions to fix", "exceptions_that_do_not_hold", "exceptions_not_listed"),
                             ("Chase", "open_past_due", "past_due_not_listed")):
        if f[key]:
            lines = [f"- {x['team']}: {x['do']} {x['why']}" for x in f[key]]
            if f[rest]:
                lines.append(f"- and {f[rest]} more, listed on the screen")
            out.append(f"{title}:\n" + "\n".join(lines))
    if f["proof_to_order"]:
        out.append("Proof to order:\n" + "\n".join(f"- {p['do']} ({', '.join(p['tickets'])})"
                                                   for p in f["proof_to_order"]))
    return "\n\n".join(out) or "Nothing to chase this week."


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text))


def problem(text: str, f: dict, known_tickets: set[str]) -> str:
    """Why the model text cannot be sent, or "" when it can."""
    source = json.dumps(f)
    allowed = {r["ticket"] for key in ("reopen", "exceptions_that_do_not_hold", "open_past_due") for r in f[key]}
    allowed |= set(f["closed_without_proof"]) | {t for p in f["proof_to_order"] for t in p["tickets"]}
    wanted = [r["ticket"] for r in f["reopen"]]
    missing = [t for t in wanted if not re.search(rf"(?<![\w-]){re.escape(t)}(?![\w-])", text)]
    if missing:
        return f"it left out {', '.join(missing)}"
    stray = sorted(t for t in known_tickets - allowed
                   if re.search(rf"(?<![\w-]){re.escape(t)}(?![\w-])", text, re.IGNORECASE))
    stray += sorted(set(re.findall(r"\b[A-Z]{2,}-\d+\b", text)) - set(re.findall(r"\b[A-Z]{2,}-\d+\b", source)))
    if stray:
        return f"it named a ticket that is not on the list: {stray[0]}"
    if "%" in text or re.search(r"\bper ?cent\b", text, re.IGNORECASE):
        return "it gave a percentage of its own"
    invented = sorted(numbers(text) - numbers(source))
    if invented:
        return f"it used a number that is not in the data: {invented[0]}"
    # "must be fixed" is an ask; any other "fixed" reads as a claim, so it is refused.
    asks = re.sub(r"\b(?:not|(?:must|should|to|can|will) be|(?:until|before|once) (?:it is|they are))\s+(?:\w+ly )?"
                  r"(?:fixed|resolved|remediated|patched|mitigated)\b", "", text, flags=re.IGNORECASE)
    claim = re.search(r"\b(compliant|all clear|no (further )?risk|on track|fixed|resolved|remediated|patched|"
                      r"mitigated)\b", asks, re.IGNORECASE)
    if claim:
        return f"it claimed something is '{claim.group(0)}'"
    return ""


def gateway(system: str, prompt: str) -> tuple[str, str]:
    request = urllib.request.Request(
        os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions",
        data=json.dumps({"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                         "max_tokens": 400}).encode(),
        headers={"content-type": "application/json", "user-agent": "closed-finding-proof-desk"})
    with urllib.request.urlopen(request, timeout=20) as response:
        data = json.loads(response.read(200_000))
    if data.get("x_tier") == "offline":
        raise RuntimeError("no model available")
    return data["choices"][0]["message"]["content"].strip(), data.get("x_label") or data.get("model") or "model"


def write(result: dict, chat=gateway) -> dict:
    f = facts(result)
    head = headline(result)
    why = "No model is configured."
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, label = chat(SYSTEM, json.dumps(f))
            refused = problem(text, f, {t for r in result["findings"] for t in r["tickets"]})
            if not refused:
                if f["reopen_not_listed"]:
                    text += f"\n\nAnd {f['reopen_not_listed']} more to reopen, listed on the screen."
                return {"text": f"{head}\n\n{text}", "source": "model", "label": str(label),
                        "detail": "Checked: it names the tickets to reopen and adds no ticket id or figure in digits of its own."}
            why = f"The model draft was refused: {refused}."
        except (OSError, http.client.HTTPException, RuntimeError, KeyError, IndexError, TypeError, ValueError, AttributeError):
            why = "The model did not answer."
    return {"text": f"{head}\n\n{template(f)}", "source": "rules", "label": "rule-based template", "detail": why}
