"""Discovery notes -> requirements. The model points at sentences; code classifies the fit and gates the deal."""
from __future__ import annotations

import re

from . import llm

SAMPLE_NOTES = """Harbor Supply discovery call, ops analytics team.
We cannot launch unless the analyst only answers from our approved metric definitions.
Branch managers must only see rows for their own region before go-live.
Contact emails and names must never appear in an answer, per our privacy policy.
Our auditors need a log of every question, the SQL that ran and who asked.
We expect about 400 branch users asking questions on Monday mornings.
Orders should be no more than one hour stale.
We need answers inside Slack at launch.
It would be nice to get a weekly summary by email.
Finance wants gross margin by category, which lives in a spreadsheet today."""

KINDS = ["launch_blocker", "compliance", "scale", "nice_to_have"]
# fit: product = shipped, config = shipped but set up per partner, custom = implementation work, gap = roadmap decision
CAPABILITIES = [
    {"id": "semantic_layer", "words": ["metric definition", "approved metric", "definitions"], "fit": "product",
     "option": "Analyst plans against the dbt semantic layer only; free-form SQL off.",
     "tradeoff": "Fewer questions answerable on day one; every answer matches finance."},
    {"id": "row_access", "words": ["own region", "only see rows", "row-level", "permission"], "fit": "config",
     "option": "Warehouse row-access policy keyed on the asker's identity.",
     "tradeoff": "Needs per-user warehouse identity; a shared service account cannot do it."},
    {"id": "pii", "words": ["email", "emails", "privacy", "pii", "names must never"], "fit": "product",
     "option": "Contact columns are left out of the semantic layer and denied at query time.",
     "tradeoff": "Look-ups of a named contact stay in the CRM."},
    {"id": "audit", "words": ["auditor", "audit", "log of every"], "fit": "product",
     "option": "Question, plan, SQL and asker written to an audit table in the partner's warehouse.",
     "tradeoff": "Question text is stored; retention period needs the partner's call."},
    {"id": "concurrency", "words": ["users", "concurrent", "monday", "peak"], "fit": "config",
     "option": "Dedicated warehouse compute with result caching per plan.",
     "tradeoff": "Cost rises with peak; caching trades freshness."},
    {"id": "freshness", "words": ["stale", "fresh", "latency", "real time", "real-time"], "fit": "config",
     "option": "Raise connector sync frequency to 15 minutes and show last-sync time on answers.",
     "tradeoff": "More sync volume, so higher usage cost."},
    {"id": "chat_surface", "words": ["slack", "teams"], "fit": "custom",
     "option": "Thin chat adapter over the analyst API, owned by the implementation.",
     "tradeoff": "Custom code to maintain; promote to product after a second partner asks."},
    {"id": "digest", "words": ["weekly summary", "digest", "by email"], "fit": "custom",
     "option": "Scheduled job that calls the analyst API and mails the result.",
     "tradeoff": "Outside the product's permission model unless it runs as each recipient."},
    {"id": "external_source", "words": ["spreadsheet", "margin"], "fit": "gap",
     "option": "Connect the spreadsheet as a source, model cost in dbt, then add a margin metric.",
     "tradeoff": "Blocks margin questions until finance signs off a definition."},
]
QUESTIONS = {"row_access": "Which identity provider maps users to a region?",
             "concurrency": "What response time is acceptable at the Monday peak?",
             "audit": "How long must question logs be kept?",
             "external_source": "Who owns the cost spreadsheet and its definition of margin?",
             "chat_surface": "Slack workspace approval: who signs off the app install?"}

SYSTEM = ("Label the numbered call-note lines that state a customer requirement. Each output line is the line "
          "number, a "
          f"space, then one of {', '.join(KINDS)}. Example output:\n3 compliance\n5 scale\n6 launch_blocker\n"
          "Output only such lines.")


def sentences(notes: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", notes) if len(s.strip()) > 15]


def rules_kind(sentence: str) -> str | None:
    s = sentence.lower()
    if re.search(r"privacy|auditor|audit|policy|gdpr|hipaa|soc ?2|never appear|retention|residency", s):
        return "compliance"
    if re.search(r"nice to|would be nice|someday|eventually|later", s):
        return "nice_to_have"
    if re.search(r"\busers\b|stale|concurren|peak|rows a day|volume|latency|per second", s):
        return "scale"
    if re.search(r"cannot launch|before go-live|at launch|blocker|\bmust\b|need|require|want|should|expect", s):
        return "launch_blocker"
    return None


def capability(sentence: str) -> dict | None:
    s = sentence.lower()
    scored = [(sum(len(w) for w in c["words"] if re.search(rf"\b{re.escape(w)}", s)), i, c)
              for i, c in enumerate(CAPABILITIES)]
    best = max(scored, key=lambda t: (t[0], -t[1]))
    return best[2] if best[0] else None


def parse_model(text: str, notes: str) -> tuple[list[tuple[str, str]], int]:
    """The model cites sentence numbers, so a quote can only be the partner's own words."""
    known = dict(enumerate(sentences(notes), 1))
    kept, dropped = [], 0
    for number, kind in re.findall(r"^\W*(\d+)\W+([a-z_]+)", text.lower(), re.M):
        original = known.pop(int(number), None)
        if original and kind in KINDS:
            kept.append((kind, original))
        else:
            dropped += 1
    return kept, dropped


def extract(notes: str, use_model: bool = True, visitor: str = "") -> dict:
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences(notes), 1))
    reply = llm.chat(SYSTEM, numbered, visitor, max_tokens=110) if use_model else None
    source = llm.source_label(reply) if use_model else "offline rules (model off)"
    found, dropped = parse_model(reply.text, notes) if reply else ([], 0)
    by_model = {q for _, q in found}
    # Rules sweep behind the model, so a requirement it skipped still reaches the list.
    added = [(k, s) for s in sentences(notes) if s not in by_model and (k := rules_kind(s))]
    if reply and not found:
        source = llm.source_label(reply, used_fallback=True)
    requirements = []
    order = {s: i for i, s in enumerate(sentences(notes))}
    for kind, quote in sorted(found + added, key=lambda t: order[t[1]]):
        # Words the partner used outrank the model's reading.
        stated = rules_kind(quote)
        if stated in ("compliance", "nice_to_have", "scale"):
            kind = stated
        elif re.search(r"cannot launch|before go-live|at launch|blocker", quote.lower()):
            kind = "launch_blocker"
        cap = capability(quote)
        requirements.append({
            "id": f"R{len(requirements) + 1}", "kind": kind, "quote": quote,
            "found_by": "model" if quote in by_model else "rules",
            "capability": cap["id"] if cap else None, "fit": cap["fit"] if cap else "gap",
            "option": cap["option"] if cap else "No matching capability: needs a product decision.",
            "tradeoff": cap["tradeoff"] if cap else "Unknown until scoped.",
        })
    return {"requirements": requirements, "source": source, "rejected_model_lines": dropped}


def open_items(requirements: list[dict]) -> list[dict]:
    items = []
    for r in requirements:
        if r["fit"] == "gap":
            items.append({"id": f"G-{r['id']}", "type": "product gap", "text": r["quote"], "owner": "Product",
                          "blocking": r["kind"] != "nice_to_have", "decision": None})
        if question := QUESTIONS.get(r["capability"] or ""):
            items.append({"id": f"Q-{r['id']}", "type": "open question", "text": question, "owner": "Partner",
                          "blocking": r["kind"] in ("launch_blocker", "compliance"), "decision": None})
    return items


def gate(requirements: list[dict], items: list[dict], eval_passed: bool) -> dict:
    waiting = [i["id"] for i in items if i["blocking"] and not i["decision"]]
    reasons = []
    if not requirements:
        reasons.append("no requirements on paper yet")
    if waiting:
        reasons.append(f"{len(waiting)} blocking item(s) without a decision: {', '.join(waiting)}")
    if not eval_passed:
        reasons.append("analyst eval gate is failing")
    return {"technical_yes": not reasons, "reasons": reasons}


def spec_markdown(requirements: list[dict], items: list[dict], verdict: dict) -> str:
    out = ["# Integration spec: Harbor Supply AI analyst pilot", "",
           f"Technical yes: {'YES' if verdict['technical_yes'] else 'NOT YET'}", ""]
    for kind in KINDS:
        rows = [r for r in requirements if r["kind"] == kind]
        if rows:
            out += [f"## {kind.replace('_', ' ').capitalize()}", ""]
            for r in rows:
                out += [f"- **{r['id']} ({r['fit']})** \"{r['quote']}\"", f"  - Approach: {r['option']}",
                        f"  - Tradeoff: {r['tradeoff']}"]
            out.append("")
    out += ["## Open questions, gaps and decisions", ""]
    for i in items:
        state = f"decided: {i['decision']}" if i["decision"] else "open"
        out.append(f"- {i['id']} [{i['type']}, {i['owner']}{', blocking' if i['blocking'] else ''}] "
                   f"{i['text']} ({state})")
    return "\n".join(out) + "\n"


