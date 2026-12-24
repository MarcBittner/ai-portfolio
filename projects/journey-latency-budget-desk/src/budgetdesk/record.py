"""The decision record is written by rules. A model may write only the covering note, and code checks its figures."""
import os
import re

import httpx

from .rules import seconds

SYSTEM = (
    "You are a staff engineer writing a short note to several engineering teams who do not report to you. "
    "Use only the facts given. Begin with exactly 'The plan goes ahead.' or 'The plan does not go ahead.' Then say, for each team named, what it is asked "
    "to change and why its own dashboard did not show the problem. Plain words, no greeting, no headings, under 150 "
    "words. Copy every figure with its unit exactly as given and add no other figure.")
FIGURE = re.compile(r"(\d+(?:[.,]\d+)*)\s*(%|percent\b|ms\b|milliseconds?\b|seconds?\b|secs?\b|s\b)?", re.IGNORECASE)

STOPS = re.compile(r"\b(not go(ing)? ahead|not go forward|not proceed|not approved|refused|reject\w*|no go|on hold)\b")
GOES = re.compile(r"\b(goes ahead|can go ahead|may go ahead|may proceed|is approved)\b")


def _figures(text: str) -> set[tuple[str, str]]:
    out = set()
    for number, unit in FIGURE.findall(text):
        unit = unit.lower()
        unit = "%" if unit in ("%", "percent") else "ms" if unit.startswith("m") else "s" if unit else ""
        number = number.replace(",", "")
        out.add((number.rstrip("0").rstrip(".") if "." in number else number, unit))
    return out


def facts(r: dict) -> str:
    lines = [{"go": "Decision: the plan goes ahead.", "no": "Decision: the plan does not go ahead.",
              "refused": "Decision: the plan does not go ahead. It is refused."}[r["verdict"]]]
    lines += [f"Refused because: {x}" for x in r["refusals"]]
    lines += [f"Asked of {c['team']}: {c['label']}." for c in r["changes"]] or ["No change is proposed yet."]
    for today, then in zip(r["today"], r["journeys"], strict=True):
        lines.append(f"{today['name']}: the promise is {seconds(today['promise_ms'])}. Late today: {today['late']} of "
                     f"{today['n']}. Late with the plan: {then['late']} of {then['n']}. At most {then['allowed']} may "
                     f"be late. End with a person under the plan: {then['handover_pct']:.1f}%.")
        lines += [f"Still open for {then['name']}: {w}." for w in then["why"]]
    budgeted = [s for s in r["steps"] if s["budget_ms"]]
    if budgeted and all(s["inside_budget"] for s in budgeted):
        lines.append("Every step is inside the budget its team set for one call.")
    top = r["steps"][0]
    if top["late_wait"]:
        lines.append(f"In a late request the wait at {top['step']} ({top['team']}) is {seconds(top['late_wait'])} on "
                     f"average, of which {seconds(top['late_failed'])} is failed calls.")
    return "\n".join(lines)


def problem(text: str, r: dict) -> str:
    """Why a model's note may not be shown, or nothing."""
    if not text.strip() or len(text.split()) > 220:
        return "The model's note was empty or too long"
    known = _figures(facts(r))
    bare = {n for n, _ in known}
    for number, unit in sorted(_figures(text)):
        if (number, unit) not in known and (unit or number not in bare):
            return f"The model's note held a figure that is not in the replay: {number} {unit}".rstrip()
    low = text.lower()
    missing = sorted({c["team"] for c in r["changes"] if c["team"].lower() not in low})
    if missing:
        return f"The model's note left out {', '.join(missing)}"
    go = r["verdict"] == "go"
    opposite = STOPS if go else GOES
    if not low.strip().startswith("the plan goes ahead" if go else "the plan does not go ahead") or opposite.search(low):
        return "The model's note got the decision wrong"
    return ""


def plain_note(r: dict) -> str:
    if r["verdict"] == "go":
        text = "The plan goes ahead. "
    else:
        text = "The plan does not go ahead. "
        text += " ".join(r["refusals"]) or " ".join(f"{j['name']}: {w}." for j in r["journeys"] for w in j["why"])
        text += " "
    for c in r["changes"]:
        text += f"{c['team']}: {c['label']}. "
    top = r["steps"][0]
    if top["late_wait"]:
        text += (f"In a late request the wait at {top['step']} is {seconds(top['late_wait'])} on average, and "
                 f"{seconds(top['late_failed'])} of it is failed calls. ")
        if top["inside_budget"]:
            text += (f"The dashboard of {top['team']} stays green because it counts each call on its own, for all "
                     "journeys together. ")
    return text.strip()


def gateway(system: str, prompt: str, visitor: str) -> tuple[str, str]:
    """Ask an OpenAI-compatible address; returns the text and the name of the model that wrote it."""
    body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "max_tokens": 400}
    if os.environ.get("LLM_MODEL"):
        body["model"] = os.environ["LLM_MODEL"]
    headers = {"x-visitor-id": visitor}
    if os.environ.get("LLM_API_KEY"):
        headers["authorization"] = f"Bearer {os.environ['LLM_API_KEY']}"
    answer = httpx.post(os.environ["LLM_GATEWAY_URL"].rstrip("/") + "/v1/chat/completions", json=body, headers=headers,
                        timeout=25)
    answer.raise_for_status()
    d = answer.json()
    if d.get("x_tier") == "offline":
        raise ValueError("no model available")
    return d["choices"][0]["message"]["content"].strip(), str(d.get("x_label") or d.get("model") or "language model")


def note(r: dict, visitor: str = "", chat=gateway) -> dict:
    why = "No model is connected"
    if chat is not gateway or os.environ.get("LLM_GATEWAY_URL"):
        try:
            text, name = chat(SYSTEM, facts(r), visitor)
            why = problem(text, r)
            if not why:
                return {"text": text, "written_by": "model", "source": name,
                        "check": "Its figures, the teams and the decision match the replay"}
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, TypeError, IndexError, AttributeError):
            why = "The model did not answer"
    return {"text": plain_note(r), "written_by": "rules", "source": "Written by rules", "check": why}


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def markdown(r: dict, text: str) -> str:
    verdict = {"go": "GO", "no": "NO GO", "refused": "NO GO (refused)"}[r["verdict"]]
    out = [f"# Decision record: {verdict}", "", text, "", "## Changes", ""]
    out += [f"- **{c['team']}**: {c['label']}" for c in r["changes"]] or ["- None proposed"]
    out += [f"- Refused: {x}" for x in r["refusals"]]
    out += ["", "## Result on the recorded requests", "",
            "| Journey | Promise | Late today | Late with the plan | Most allowed | 95th percentile | With a person |",
            "|---|---|---|---|---|---|---|"]
    for a, b in zip(r["today"], r["journeys"], strict=True):
        allowed = b["allowed"] if b["allowed"] >= 0 else "too few requests"
        out.append(f"| {_cell(b['name'])} | {b['on_time_pct']:g}% in {seconds(b['promise_ms'])} | {a['late']} of {a['n']} | "
                   f"{b['late']} of {b['n']} | {allowed} | {seconds(a['p95'])} to {seconds(b['p95'])} | "
                   f"{b['handover_pct']:.1f}% |")
    if r["budget_totals"]:
        out += ["", "## New budgets, per request with retries included", "", "| Team | Step | Journey | Budget |",
                "|---|---|---|---|"]
        for s in r["steps"]:
            out += [f"| {_cell(s['team'])} | {_cell(s['step'])} | {_cell(b['journey'])} | {seconds(b['ms'])}"
                    f"{' (runs beside another step, not in the sum)' if b['beside'] else ''} |" for b in s["new_budgets"]]
        out += ["", "## When to go back", ""]
        out += [f"- {j['name']}: go back when {r['rollback'][j['name']]} or more of the next 100 requests are late."
                for j in r["journeys"]]
    out += ["", "## What the replay cannot know", "",
            "- The plan is judged on the same requests that suggested it. The first new week is the real test.",
            "- A call that is newly cut off counts as handed to a person, because no retry was recorded for it.",
            "- Steps are assumed to take as long side by side as they did one after the other."]
    return "\n".join(out) + "\n"
