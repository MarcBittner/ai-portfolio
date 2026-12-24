"""Tracking requirements, event quality checks and model conventions."""

import re

from . import project

VERBS = ("viewed", "signed_up", "attended", "cancelled", "clicked", "started", "completed", "joined", "rated")
BANNED = {"support_reason", "diagnosis", "concern", "email", "full_name", "phone", "notes", "free_text"}


def requirement_problems(name: str, properties: list[str], existing: list[str]) -> list[str]:
    problems = []
    if not re.fullmatch(r"[a-z]+(_[a-z]+)+", name) or not name.endswith(tuple(f"_{v}" for v in VERBS)):
        problems.append(f"Name must be object_action in snake_case and end in a past-tense action such as {', '.join(VERBS[:4])}.")
    if name in existing:
        problems.append("This event is already in the lexicon.")
    banned = sorted(BANNED & {p.lower() for p in properties})
    if banned:
        problems.append(f"Health text or contact details may not be sent to analytics: {', '.join(banned)}.")
    for needed in ("session_id", "platform"):
        if needed not in properties:
            problems.append(f"Required property missing: {needed}.")
    return problems


def event_findings(con, lexicon: list[dict]) -> list[dict]:
    plan = {e["event_name"]: e["required_properties"].split("|") for e in lexicon}
    out = []

    def add(problem, event, platform, count, fix):
        if count:
            out.append({"problem": problem, "event": event, "platform": platform, "events": count, "fix": fix})

    for r in project.rows(con, "select event_name, platform, count(*) n from stg_mixpanel__events group by 1,2 order by 1,2"):
        if r["event_name"] not in plan:
            add("Name not in the lexicon", r["event_name"], r["platform"], r["n"],
                "Send group_session_signed_up exactly as written in the lexicon.")
    for name, props in plan.items():
        for p in props:
            for r in project.rows(con, "select platform, count(*) n from stg_mixpanel__events where event_name = ? "
                                       "and not list_contains(property_names, ?) group by 1 order by 1", [name, p]):
                add(f"Required property {p} missing", name, r["platform"], r["n"], f"Set {p} before the event is sent.")
    for p in sorted(BANNED):
        for r in project.rows(con, "select event_name, platform, count(*) n from stg_mixpanel__events "
                                   "where list_contains(property_names, ?) group by 1,2", [p]):
            add(f"Banned property {p} (health text or contact)", r["event_name"], r["platform"], r["n"],
                "Remove it in the app and delete what Mixpanel already stored.")
    for r in project.rows(con, "select event_name, json_extract_string(properties, '$.platform') platform, "
                               "count(*) - count(distinct insert_id) n from mixpanel_events group by 1,2 order by 1,2"):
        add("Sent twice (retry)", r["event_name"], r["platform"], r["n"],
            "Staging removes them by insert_id. Fix the retry in the app too.")
    return out


def model_review() -> list[dict]:
    docs = project.docs()
    out = []
    for name, m in project.models().items():
        doc = docs.get(name, {})
        cols = doc.get("columns", [])
        layer = m["layer"]
        prefix = {"staging": ("stg_",), "marts": ("fct_", "mart_", "dim_"), "legacy": ("legacy_",)}[layer]
        checks = {
            "Name matches its layer": name.startswith(prefix),
            "Model and columns described": bool(doc.get("description")) and bool(cols)
            and all(c.get("description") for c in cols),
            "Key tested unique and not null": any(
                {"unique", "not_null"} <= set(c.get("data_tests", [])) for c in cols),
            "Only staging and legacy read raw sources": layer != "marts" or not m["sources"],
            "Columns listed, no select *": not re.search(r"select\s+\*", m["sql"], re.IGNORECASE),
        }
        failed = [k for k, ok in checks.items() if not ok]
        out.append({"model": name, "layer": layer, "reads": m["refs"] + [f"raw.{s}" for s in m["sources"]],
                    "failed": failed,
                    "verdict": "Deprecating" if layer == "legacy" else ("Meets conventions" if not failed else "Change requested")})
    return out


def draft_review(sql: str) -> list[str]:
    notes = []
    if not sql.strip():
        return ["Paste a model to review."]
    if re.search(r"select\s+\*", sql, re.IGNORECASE):
        notes.append("List the columns. select * lets an upstream change reach Looker unreviewed.")
    if re.search(r"(from|join)\s+(?!\{\{)[a-z_]+\.[a-z_.]+", sql, re.IGNORECASE):
        notes.append("A table is named directly. Use ref() or source() so lineage and CI see it.")
    if "source(" in sql:
        notes.append("Only staging models read raw sources. A mart reads staging through ref().")
    if "legacy_" in sql:
        notes.append("This reads a table that is being removed. Use the mart that replaces it.")
    return notes or ["No convention problems found. Add a description and a key test in schema.yml."]
