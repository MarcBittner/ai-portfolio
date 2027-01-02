"""Turn the worked-out deliveries into what the page shows."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from reportforecast import engine, plancheck
from reportforecast.engine import CHOICES, day_words, time_words

LOST = ("fails", "skipped")
CHOICE_WORDS = {"tonight": "Tonight", "thursday": "March 18", "partner": "Each partner after it confirms"}


class Refused(Exception):
    """An approval the server does not accept."""


def words(names):
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def when_words(d):
    zone = ZoneInfo(d.zone)
    # The schedule's own wall time: a skipped run has no instant to convert.
    wall = engine.local(d.local, zone)
    hour, minute = int(d.local[11:13]), d.local[14:16]
    text = f"{day_words(wall, zone)}, {hour % 12 or 12}:{minute} {'AM' if hour < 12 else 'PM'}"
    return text + (" Phoenix time" if d.zone == "America/Phoenix" else "")


def what_to_do(estate, choice, d, count):
    partner = estate.partners[d.partner]
    name = f"Partner {partner.name}"
    end = engine.window_of(estate.ours("old"))[1]
    if d.cause == "clock":
        return "Move this job to a time every night has, for example 3:30 AM, or write its schedule in UTC."
    if d.cause == "ours-ended":
        if choice == "partner" and partner.loads and partner.loads > end:
            files = "this file" if count == 1 else f"these {count} files"
            return (f"{name}: no date of ours can save {files}. Ask them to load it by "
                    f"{day_words(end - timedelta(days=1))}.")
        return "Switch this partner to the new certificate before the old one ends."
    if d.cause == "not-loaded":
        return f"Do not switch {name} before {day_words(partner.loads)}."
    if d.cause == "holds-one":
        return f"Switch {name} in the same hour it changes: {time_words(partner.loads)} New York time."
    if d.cause == "partner-ended":
        return f"Ask {name} for its new certificate now and attach it before the old one ends."
    if d.cause == "not-attached":
        return (f"Attach the newer certificate to {name}'s entry: one line of Terraform, "
                "a pull request of its own.")
    if d.cause == "set-inactive":
        return f"Find out who set the early stop date on {name}'s certificate, and move it before it takes effect."
    return f"Ask {name} whether it has loaded our new certificate."


def delivery_view(d):
    state = {"arrives": "Arrives", "fails": "Will not arrive", "unknown": "Not known", "skipped": "Does not run"}
    return {"when": when_words(d), "report": d.report, "partner": d.partner.title(), "state": d.state,
            "word": state[d.state], "why": d.reason, "tried_twice": len(d.attempts) > 1}


def jobs_view(estate, choice, found):
    by_job = {}
    for d in found:
        if d.state != "arrives":
            by_job.setdefault(d.job, []).append(d)
    rows = []
    for affected in by_job.values():
        first = affected[0]
        lost = [d for d in affected if d.state in LOST]
        unknown = len(affected) - len(lost)
        reasons, todo = [], []
        for cause in dict.fromkeys(d.cause for d in affected):
            same = [d for d in affected if d.cause == cause]
            reasons.append(same[0].reason)
            todo.append(what_to_do(estate, choice, same[0], len(same)))
        day = first.local[:10]
        around = [d for d in found if d.partner == first.partner and d.local[:10] == day and d.job != first.job]
        rows.append({
            "key": first.job, "report": first.report, "partner": first.partner.title(), "first": when_words(first),
            "lost": len(lost), "unknown": unknown,
            "state": "fails" if lost else "unknown",
            "word": "Will not arrive" if lost else "Not known",
            "why": reasons, "todo": list(dict.fromkeys(todo)),
            "nights": [delivery_view(d) for d in affected],
            "same_day": [delivery_view(d) for d in around],
        })
    return rows


def totals(found):
    return sum(d.state in LOST for d in found), sum(d.state == "unknown" for d in found)


def headline(found):
    lost, unknown = totals(found)
    text = f"{lost} of {len(found)} deliveries will not arrive."
    if unknown:
        text += f" For {unknown} more we cannot tell."
    first = next((d for d in found if d.state in LOST), None)
    if first:
        text += f" The first: {when_words(first)}, {first.report} to Partner {first.partner.title()}."
    return text


def ways_back(estate, step):
    groups = {}
    for partner in step["partners"]:
        groups.setdefault(step["way_back"][partner], []).append(partner)
    end = engine.window_of(estate.ours("old"))[1]
    lines = []
    for until, partners in groups.items():
        names = words(partners)
        if until is None:
            if step["at"][partners[0]] >= end:
                lines.append(f"No way back for {names}: by then the old certificate has ended.")
            else:
                lines.append(f"No way back for {names}: by then it holds only the new certificate.")
            continue
        why = ("after that the old certificate has ended and going back stops the files."
               if until == end else
               "after that the partner holds only the new certificate and going back stops the files.")
        lines.append(f'Way back: set {names} to "old". Works until {time_words(until)} New York time; {why}')
    return lines


def steps_view(estate, choice, approved):
    if choice == "none":
        return []
    shown = []
    for number, step in enumerate(engine.steps(estate, choice)):
        plan = plancheck.plan_for(choice, number)
        problems = plancheck.check(plan, step["partners"])
        changed = sum(r["change"]["actions"] == ["update"] for r in plan["resource_changes"])
        first = step["at"][step["partners"][0]]
        shown.append({
            "day": day_words(first),
            "hour": time_words(first).split(", ")[-1] + " New York time",
            "partners": [p.title() for p in step["partners"]],
            "lines": [f'-  {p:<8}= "old"\n+  {p:<8}= "new"' for p in step["partners"]],
            "plan": f"0 to add, {changed} to change, 0 to destroy",
            "problems": problems,
            "ways_back": ways_back(estate, step),
            "approved": number < approved,
            "can_approve": number == approved and not problems,
        })
    return shown


def compare_line(estate):
    parts, unsure = [], 0
    for choice, label in {"none": "No switch", **CHOICE_WORDS}.items():
        lost, unknown = totals(engine.work_out(estate, choice))
        parts.append(f"{label}: {lost}.")
        unsure = max(unsure, unknown)
    line = "Report files lost in 30 nights, by when we switch. " + " ".join(parts) + " No date saves every file."
    silent = [f"Partner {p.name}" for p in estate.partners.values() if p.loads is None]
    if unsure and silent:
        line += f" Up to {unsure} more cannot be told: {words(silent)} has not said whether it loaded the new one."
    return line


def proof(estate):
    answers = engine.table()
    agree, disagree, missing, skipped = 0, [], 0, 0
    for choice in CHOICES:
        result = engine.compare(estate, choice, answers)
        agree += result["agree"]
        missing += result["missing"]
        disagree += [{"choice": choice, **row} for row in result["disagree"]]
        skipped += sum(d.state == "skipped" for d in engine.work_out(estate, choice))
    checked = agree + len(disagree) + missing
    return {"checked": checked, "agree": agree, "missing": missing, "disagree": disagree, "skipped": skipped,
            "made_with": answers["made_with"]}


def harmless(estate):
    return [f"Partner {c['partner'].title()}'s certificate ends {day_words(engine.local(c['ends']))}, "
            f"and stops nothing before {day_words(engine.local(c['next_use']))}."
            for c in engine.ending_but_harmless(estate)]


def alarm(estate):
    return [{"whose": "Our" if c["owner"] == "ours" else f"Partner {c['owner'].title()}'s", "days": c["days"]}
            for c in engine.amazon_alarm(estate)]


def plan_text(estate, choice, jobs):
    if choice == "none":
        return ""
    lines = [f"Certificate switch: {CHOICE_WORDS[choice].lower()}. Made-up data; nothing is applied.", ""]
    for step in engine.steps(estate, choice):
        first = step["at"][step["partners"][0]]
        lines.append(f"{time_words(first)} New York time")
        for partner in step["partners"]:
            info = estate.partners[partner]
            ask = ("ask whether they loaded our new certificate" if info.loads is None
                   else f"confirm they load our new certificate on {day_words(info.loads)}" if info.loads > engine.NOW
                   else "nothing to ask")
            lines.append(f'  {partner}: "old" -> "new"; {ask}')
        lines.append("  Check the next morning that every file to these partners got its receipt.")
        lines += [f"  {line}" for line in ways_back(estate, step)]
        lines.append("")
    lines.append("Also this week:")
    seen = dict.fromkeys(t for j in jobs for t in j["todo"])
    lines += [f"  {t}" for t in seen]
    return "\n".join(lines)


def check(estate, choice, approved=0):
    if choice not in CHOICES:
        raise Refused("Unknown choice.")
    count = 0 if choice == "none" else len(engine.steps(estate, choice))
    if not isinstance(approved, int) or isinstance(approved, bool) or not 0 <= approved <= count:
        raise Refused("That step does not exist.")
    found = engine.work_out(estate, choice)
    lost, unknown = totals(found)
    jobs = jobs_view(estate, choice, found)
    after = None
    if approved:
        then = engine.work_out(estate, choice, approved)
        after = {"headline": headline(then), "lost": totals(then)[0], "steps": approved, "of": count}
    always = set.intersection(*({(d.job, d.local) for d in engine.work_out(estate, c) if d.state in LOST}
                                for c in CHOICES[1:]))
    return {
        "choice": choice, "headline": headline(found), "lost": lost, "unknown": unknown, "total": len(found),
        "always": len(always), "jobs": jobs, "steps": steps_view(estate, choice, approved),
        "approved": approved, "after_approval": after, "proof": proof(estate),
        "plan_text": plan_text(estate, choice, jobs),
    }


def approve(estate, choice, approved):
    """Approve the next step for this visitor. Nothing is applied anywhere."""
    current = check(estate, choice, approved)
    if approved >= len(current["steps"]):
        raise Refused("There is no further step to approve.")
    step = engine.steps(estate, choice)[approved]
    problems = plancheck.check(plancheck.plan_for(choice, approved), step["partners"])
    if problems:
        raise Refused(" ".join(problems))
    return check(estate, choice, approved + 1)


def start(estate):
    committed = plancheck.committed()
    return {"compare": compare_line(estate), "harmless": harmless(estate), "alarm": alarm(estate),
            "jobs": len(estate.schedules), "partners": len(estate.partners), "certificates": len(estate.certificates),
            "planned_with": f"Terraform {committed['terraform']}, AWS provider {committed['provider_aws']}"}
