"""The status update and review draft, and a replay of a monitor rule over a week."""

from . import data, triage


def update(alert, impact, done, next_update, actions):
    d = triage.diagnose(alert)
    missing = [name for name, value in (("who is affected", impact), ("what was done", done), ("time of the next update", next_update)) if not value.strip()]
    found = [label for pattern, label in triage.SECRETS if pattern.search(f"{impact}\n{done}\n{next_update}")]
    if missing or found:
        return {"ready": False, "missing": missing, "remove": found, "update": "", "review": ""}
    text = "\n".join([
        f"[{d['severity']}] {alert['title']} ({alert['service']})",
        f"Started: {alert['started']}",
        f"Affected: {impact.strip()}",
        f"Cause so far: {d['title']}.",
        f"Done: {done.strip()}",
        f"Next update: {next_update.strip()}",
    ])
    tried = [triage.act(alert, a) for a in actions]
    review = "\n".join([
        f"Post-incident review (draft): {alert['title']}",
        f"Severity: {d['severity']}. Alert: {alert['monitor']['name']} above {alert['monitor']['threshold']}{alert['monitor']['unit']}.",
        "Evidence:",
        *[f"- {e}" for e in d["evidence"]],
        "Actions tried:",
        *([f"- {t['action']}: {t['label'].lower()}. {t['text']}" for t in tried] or ["- none yet"]),
        "Root cause: to confirm.",
        "Follow-up and owner: to fill in.",
    ])
    return {"ready": True, "missing": [], "remove": [], "update": text, "review": review}


def replay(threshold, readings_in_a_row):
    rows = []
    for name, real, readings in data.WEEK:
        run = longest = 0
        for value in readings:
            run = run + 1 if value > threshold else 0
            longest = max(longest, run)
        rows.append({"name": name, "real": real, "paged": longest >= readings_in_a_row})
    return {
        "rows": rows,
        "pages": sum(r["paged"] for r in rows),
        "false": sum(r["paged"] and not r["real"] for r in rows),
        "missed": sum(r["real"] and not r["paged"] for r in rows),
    }
