"""The queue and the shared building blocks, worked out afresh from the forms on every call."""
import json
from pathlib import Path

from . import reading, rules

SAMPLE = json.loads((Path(__file__).parent / "ideas.json").read_text())
PATTERN_ORDER = ("plain", "search", "agent", "not_now")
FREQUENCY_ORDER = ("daily", "weekly", "monthly")
ORDER_RULE = ("Ideas that can be built come first. Then fewer approvals, then the simpler way of building, "
              "then tools that would run daily before weekly or monthly ones.")


def blocks_needed(form: dict, pattern: str) -> list[str]:
    if pattern == "not_now":
        return []
    model = rules.model_used(pattern)
    table = (
        (model and form["source"] != "none", f"Document search over the {rules.FIELDS['source'][1][form['source']]}"),
        (model and form["data"] in ("phi", "staff"), "Personal-data filter"),
        (form["action"] == "acts" or form["reader"] == "member", "Approval step"),
        (model, "Evaluation runner"),
        (pattern == "agent", "Step log"),
    )
    return [name for needed, name in table if needed]


def _key(idea):
    d, f = idea["decision"], idea["form"]
    return (d["pattern"] == "not_now", len(d["reviews"]), PATTERN_ORDER.index(d["pattern"]),
            FREQUENCY_ORDER.index(f["frequency"]))


def _why_here(idea, ahead):
    if ahead is None:
        return "First in the queue. " + ORDER_RULE
    mine, other = _key(idea), _key(ahead)
    reasons = ("it can be built and this cannot", "it needs fewer approvals", "it is simpler to build",
               "it would be used more often")
    for i, reason in enumerate(reasons):
        if mine[i] != other[i]:
            return f"Behind “{ahead['name']}” because {reason}."
    return f"After “{ahead['name']}”: equal on every count, so the earlier request goes first."


def build(changes: dict[str, dict], added: list[dict]) -> dict:
    ideas = []
    for source in SAMPLE + added:
        form = source["form"] | changes.get(source["id"], {})
        facts = source["facts"] if "facts" in source else reading.recorded(source["id"])
        facts = reading.verified(facts, source["text"])
        ideas.append({
            "id": source["id"], "name": source["name"], "department": source["department"], "text": source["text"],
            "form": form, "decision": rules.decide(form), "facts": facts,
            "read_by": source.get("read_by", "recorded answers of a Claude model"),
            "contradictions": reading.contradictions(facts, form),
        })
    ideas.sort(key=_key)

    users: dict[str, list[str]] = {}
    built_by: dict[str, str] = {}
    for place, idea in enumerate(ideas, 1):
        needed = blocks_needed(idea["form"], idea["decision"]["pattern"])
        idea["place"] = place
        idea["why_here"] = _why_here(idea, ideas[place - 2] if place > 1 else None)
        idea["builds"] = [b for b in needed if b not in built_by]
        idea["reuses"] = [b for b in needed if b in built_by]
        for name in needed:
            built_by.setdefault(name, idea["id"])
            users.setdefault(name, []).append(idea["id"])
    blocks = [{"name": n, "ideas": ids, "builder": built_by[n]} for n, ids in users.items()]
    blocks.sort(key=lambda b: -len(b["ideas"]))
    return {"ideas": ideas, "blocks": blocks, "order_rule": ORDER_RULE}
