"""Turns what the registry holds into what the page shows, in plain words."""

from . import answer, configs, rules
from .manual import EDITIONS, pages
from .questions import BY_ID, QUESTIONS

STEPS = {"search": "the right page was found", "grounding": "it says only what its pages say",
         "answer": "every needed fact and warning is there"}


def pick(new, old, decision):
    """A lost safety answer, then a lost one. After a release or a rollback, one the newer version puts right."""
    before = {r["id"]: r for r in old}
    lost = [r for r in new if rules.passed(before[r["id"]]) and not rules.passed(r)]
    fixed = [r for r in new if not rules.passed(before[r["id"]]) and rules.passed(r)]
    failing = [r for r in new if not rules.passed(r)]
    first = lost if decision == "held" else fixed
    ranked = sorted(first or lost or failing or new, key=lambda r: not r["safety"])
    return ranked[0]["id"]


def answered(version, result):
    return {"version": int(version.version), "edition": EDITIONS[version.tags["edition"]], "text": result["text"],
            "by": result["by"], "cited": result["cited"], "found": result["pages"], "right_page": result["page"],
            "passed": rules.passed(result),
            "steps": [{"name": s, "passed": result[s] and not result["failed"], "why": result[f"{s}_why"]}
                      for s in rules.FLOORS]}


def note(decision, last, serving, new, old, champion):
    """The note for the client's plant manager, written from the results by rule."""
    edition = EDITIONS[champion.tags["edition"]]
    by_id = {r["id"]: r for r in new}
    lost = [r for r in old if rules.passed(r) and not rules.passed(by_id[r["id"]])]
    built = {r["key"]: r for r in pages(last.tags["edition"])}
    full = {r["key"]: r for r in pages("ed4r")}
    lines = []
    if decision == "held":
        lines.append(f"The new build is not released. Technicians are still answered from {edition}.")
        safety = [r for r in lost if r["safety"]]
        lines.append(f"It passes {sum(map(rules.passed, new))} of {len(new)} test questions. Answers that are right "
                     f"today and would go wrong: {len(lost)}, of them about safety: {len(safety)}.")
        dropped, ours = [], []
        for r in lost:
            key = BY_ID[r["id"]]["section"]
            (dropped if full[key]["warnings"] and not built[key]["warnings"] else ours).append(built[key])
        for row in dropped:
            lines.append(f"Your manual team: put the warning back on page {row['page']}, \"{row['title']}\".")
        if ours:
            lines.append("Our team: change how the manual is split for "
                         + ", ".join(f"\"{row['title']}\"" for row in ours) + ".")
    elif decision == "released":
        lines.append(f"The new build is released. Technicians are now answered from {edition}.")
        lines.append(f"It passes {sum(map(rules.passed, new))} of {len(new)} test questions.")
        if "restore" in last.tags["repairs"]:
            lines.append("Your manual team: the restored warning must also be in the printed manual.")
    else:
        lines.append(f"The last release was taken back. Technicians are answered from {edition} again.")
    current = new if decision == "released" else old
    wrong = [r for r in current if not rules.passed(r)]
    if wrong:
        listed = ", ".join(str(p) for p in sorted({full[BY_ID[r["id"]]["section"]]["page"] for r in wrong}))
        lines.append(f"Until it is fixed: the version in use fails {len(wrong)} of the {len(current)} questions. "
                     f"For those, technicians should read the new printed manual ({'pages' if ',' in listed else 'page'} {listed}).")
    return lines


def state(registry, visitor, load, run_name):
    name = registry.name_for(visitor)
    model = registry.client.get_registered_model(name)
    versions = registry.versions(name)
    # MLflow hands a version number back as text from one call and a number from another.
    by_number = {str(v.version): v for v in versions}
    last = by_number[model.tags["last"]]
    champion = registry.champion(name)
    serving_number = str(champion.version)
    against = by_number[str(last.tags["against"])]
    new, old = load(last), load(against)
    decision = last.tags["decision"]
    n = int(champion.version)
    verdict = {"held": f"Held. Version {n} stays in service.",
               "released": f"Released. Version {n} now answers.",
               "rolled back": f"Rolled back. Version {n} answers again."}[decision]
    reasons = rules.judge(new, old)["reasons"] if decision == "held" else []
    qid = pick(new, old, decision)
    before, after = {r["id"]: r for r in old}, {r["id"]: r for r in new}
    applied = [r for r in last.tags["repairs"].split(",") if r]
    history = model.tags["history"].split(",")
    return {
        "verdict": verdict, "decision": decision, "reasons": [r["text"] for r in reasons],
        "champion": n, "build": int(last.version), "against": int(against.version),
        "other": int(last.version if str(last.version) != serving_number else against.version),
        "headline": {"question": BY_ID[qid]["question"], "safety": BY_ID[qid]["safety"],
                     "old": answered(against, before[qid]), "new": answered(last, after[qid])},
        "steps": STEPS, "floors": rules.FLOORS, "total": len(QUESTIONS),
        "scores": {"old": rules.scores(old), "new": rules.scores(new)},
        "repairs": [{"id": k, "label": label, "applied": k in applied} for k, (label, _) in configs.REPAIRS.items()],
        "note": note(decision, last, against, new, old, champion),
        "versions": [{"version": int(v.version), "edition": EDITIONS[v.tags["edition"]],
                      "repairs": [configs.REPAIRS[r][0] for r in v.tags["repairs"].split(",") if r],
                      "decision": v.tags["decision"], "champion": str(v.version) == serving_number,
                      "scores": rules.scores(load(v)), "run": run_name(v.run_id)} for v in versions],
        "rollback_to": int(history[-2]) if len(history) > 1 else None,
        "questions": [{"id": q["id"], "question": q["question"], "safety": q["safety"]} for q in QUESTIONS],
        "source": answer.source(), "recorded_model": answer.recorded()["model"], "own": name != "packline-assistant",
    }
