"""The decision record an architecture review keeps: what was found, what was tried, what to run."""

from .case import Case
from .planner import make_plan
from .review import review


def markdown(case: Case, product: str) -> str:
    plan = make_plan(case, product)
    p = next(x for x in review(case)["products"] if x["name"] == product)
    verdict = {"hold": "Do not list yet", "fix": "Fix access first", "ready": "Ready to list"}[p["verdict"]]
    out = [f"# Listing decision: {product}", "", f"Review date: {case.as_of}  ", f"Decision: **{verdict}**", "", p["text"], ""]

    def section(title: str, lines: list[str]) -> None:
        if lines:
            out.extend([f"## {title}", "", *lines, ""])

    section("Read in clear without approval",
            [f"- {o['who']}: `{o['table']}.{o['column']}` ({', '.join(o['categories'])}). {o['reason']}" for o in p["open"]])
    section("Approved, but not served",
            [f"- {b['who']} ({', '.join(b['requests'])}) on `{b['table']}`: missing {', '.join(b['missing'])}"
             for b in p["blocked"]])
    section("Waiting for the data steward",
            [f"- `{w['table']}.{w['column']}`: proposed {', '.join(w['categories'])}, from {w['origin']}" for w in p["labels"]])
    for t in plan["targets"]:
        section(f"Options for {t['table'].rsplit('.', 1)[-1]}.{t['column']}",
                [f"- {'**Chosen**' if o['key'] == t['chosen'] else 'Works too' if o['ok'] else 'Rejected'}: {o['title']}. "
                 f"{o['reason']}" for o in t["options"]])
    if plan["steps"]:
        sql = []
        for i, s in enumerate(plan["steps"], 1):
            state = f"open reads after this step: {s['open']}"
            if s["cut"]:
                state += "; do not stop here: " + "; ".join(s["cut"])
            sql += [f"-- {i}. {state}", s["sql"] + ";"]
        section("Statements, in this order", ["```sql", *sql, "```"])
    section("Left for a person", [f"- {x}" for x in plan["left"]])
    section("Notes", [f"- {n}" for n in p["notes"]])
    if plan["next_end"]:
        out.append(f"Review again by {plan['next_end']['date']}, when {plan['next_end']['request']} ends. "
                   "Masks and grants do not end with an approval.")
    return "\n".join(out).rstrip() + "\n"
