"""The papers that go with a release: a change log entry and the design document, both written from the real
settings and the real test run."""
import difflib
from datetime import date

from . import ai, engine
from .models import Case, Definition


def _ids(ids: list[str], titles: dict[str, str]) -> list[str]:
    return [f"- {i}: {titles[i]}" for i in ids] or ["- none"]


def change_log(report: dict, before: Definition, after: Definition, cases: list[Case], number: int, replaces: int,
               reason: str, evidence: str, on: date, restores: int | None = None) -> str:
    titles = {c.id: c.title for c in cases}
    kind = f"Rollback to the settings of version {restores}" if restores else "Release"
    out = [f"# Version {number}, {on.isoformat()}", "", f"{kind}. Replaces version {replaces}.", f"Reason: {reason}", "",
           "## Changes"]
    for c in report["changes"]:
        proof = f"tests that see it: {', '.join(c['seen_by'])}" if c["seen_by"] else "no test sees a difference"
        out.append(f"- {c['label']}: {c['old']} -> {c['new']} ({proof})")
    if not report["changes"]:
        out.append("- none")
    out += ["", f"## Tests: {report['passed']} of {report['count']} pass, {report['passed_before']} before",
            f"Evidence: {evidence}", "", "Fixed:", *_ids(report["fixed"], titles)]
    if report["broken"]:
        out += ["", "Worked before and fails now:", *_ids(report["broken"], titles)]
    out += ["", "Known to fail:", *_ids(report["still_failing"], titles)]
    diff = list(difflib.unified_diff(ai.read_prompt(before.read).splitlines(), ai.read_prompt(after.read).splitlines(),
                                     f"version {replaces}", f"version {number}", lineterm="", n=0))
    if diff:
        out += ["", "## Reading prompt", "```diff", *diff, "```"]
    return "\n".join(out) + "\n"


def design_document(d: Definition, report: dict, cases: list[Case], number: int, evidence: str, on: date) -> str:
    titles = {c.id: c.title for c in cases}
    settings = {step: [f"  - {label}: {engine.say(p, engine.get(d, p))}" for p, label in engine.LABELS.items()
                       if p.startswith(step + ".")] for step in ("read", "lookup", "decide", "reply")}
    out = [
        f"# Solution design: purchase request agent, version {number}", "", (f"Written {on.isoformat()} from the live "
        "settings and the test run of this release."), "",
        "## Process", ("A unit mails a purchase request. The agent reads it, finds the limit in the handbook, decides "
        "the route and writes the reply. A card holder places the order. The agent buys nothing."), "",
        "## Steps",
        "1. Read request (language model, or the rule runner). Gives total, category and vendor.", *settings["read"],
        "2. Find rule (code: BM25 search over the handbook). Gives the paragraph and its limit.", *settings["lookup"],
        "3. Decide route (code, never the model).", *settings["decide"],
        "4. Write reply (language model, or the template).", *settings["reply"], "",
        "## Routes",
        "- Something is missing: ask the requester for it (4.7).",
        "- The total is above the limit: contracting office.",
        "- Earlier orders from the same vendor push it over the limit: hold for the approver (4.6)."
        if d.decide.split_days else "- Earlier orders are not counted.",
        "- No limit paragraph found: hold for the approver.",
        "- Otherwise: buy on the card.", "",
        "## Checks on the model",
        "- Each value it reads must come with a quote that is in the email.",
        "- A reply must state the decision made by code and may use only known amounts.",
        "- A rejected answer is asked for once more. After that the rule runner or the template answers.", "",
        "## Reading prompt", "```text", ai.read_prompt(d.read), "```", "",
        "## Reply prompt", "```text", ai.reply_prompt(d.reply), "```", "",
        f"## Test evidence: {report['passed']} of {report['count']} pass", f"Evidence: {evidence}", "Known to fail:",
        *_ids([r["id"] for r in report["after"] if not r["passed"]], titles),
    ]
    return "\n".join(out) + "\n"
