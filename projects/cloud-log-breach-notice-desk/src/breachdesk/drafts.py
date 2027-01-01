"""The executive summary and the agency letter: fixed sentences filled from the findings and the
visitor's answers. Who tells whom and by when comes from the same clocks as the page's table."""

from collections import Counter
from datetime import datetime

from . import actor, report, rules
from .data import AGENCIES, FIRM, LEAD, PEOPLE

KINDS = {"care-plan": "care plan", "assessment": "assessment", "roster": "client list"}
PATHS = (
    (("oauth", "token"), "with the account's own sign-in, or with the same sign-in pass from a second address"),
    (("key", "sas"), "with a storage key or signed link, tied to the same actor by address"),
    (("unknown",), "with a storage key or signed link by someone the logs cannot name; counted as reached"),
)
LEAD_AGENCY = next(agency for who, agency, *_ in PEOPLE if who == LEAD)


def files(reads):
    """What the counted downloads were: how many, of which files, when and by which way in."""
    kinds = Counter(next(k for k in KINDS if r["row"]["ObjectKey"].rsplit("/", 1)[1].startswith(k)) for r in reads)
    times = sorted(r["row"]["TimeGenerated"] for r in reads)
    return {
        "downloads": len(reads),
        "kinds": ", ".join(report.plural(n, KINDS[k]) for k, n in sorted(kinds.items())),
        "first": times[0][11:16] if times else None,
        "last": times[-1][11:16] if times else None,
        "paths": [(sum(r["finding"] in keys for r in reads), words) for keys, words in PATHS],
    }


def _due(clock):
    return report.day(clock["due"]) + (" (that date has passed)" if clock["overdue"] else "")


def _opening(agency_key):
    inv = actor.investigate()
    whose = f"of a lead nurse at {AGENCIES[LEAD_AGENCY]['name']} ({inv['account']})"
    if agency_key == LEAD_AGENCY:
        whose = f"of one of your lead nurses ({inv['account']})"
    elif agency_key:
        whose = "of a staff member who does not work for you"
    on = report.day(datetime.strptime(inv["start"][:10], "%Y-%m-%d"))
    return (f"The logs show that on {on} at {inv['start'][11:16]} UTC the account {whose} was signed in from a new "
            "country without a second factor. It then gave itself read access to every agency's files and listed "
            f"the storage keys. The alarm was raised at {inv['alarm']['TimeGenerated'][11:16]} UTC.")


def _answers(facts, assessment, agency_key):
    out = []
    if facts.noticed == "nine_days":
        out.append(f"The alarm was first seen on {report.day(assessment['today'])}; that does not move the day of "
                   "discovery.")
    if facts.encrypted == "all" or (facts.encrypted != "none" and facts.encrypted == agency_key):
        out.append("On our answer, these files were encrypted before upload with a key that was not taken.")
    elif facts.encrypted != "none" and not agency_key:
        out.append(f"On our answer, the files of {AGENCIES[facts.encrypted]['name']} were encrypted before upload "
                   "with a key that was not taken.")
    if facts.reader == "nurse" and agency_key in (None, LEAD_AGENCY):
        out.append(f"On our answer, the account's own downloads of {AGENCIES[LEAD_AGENCY]['name']} files were by "
                   "the nurse, acting in good faith; they are not counted.")
    if facts.download == "broke_off":
        out.append("On our answer, a file cut short cannot be opened; cut-short downloads do not add to the count.")
    return out


def letter(facts, assessment, key):
    agency = next(a for a in assessment["agencies"] if a["key"] == key)
    reads = rules.scope(actor.reached_reads(), facts)["reads"]
    found = files([r for r in reads if r["agency"] == key])
    clocks = {c["party"]: c for c in agency["clocks"]}
    lines = [
        f"From: {FIRM}, security team\nTo: {agency['name']}",
        (f"This is our notice to you of a security incident at {FIRM}, which keeps your clients' files. It counts "
         f"as discovered on {report.day(assessment['discovered'])}. Our contract with you asks for this report by "
         f"{_due(clocks['contract'])}."),
        _opening(key),
    ]
    lines += _answers(facts, assessment, key)
    n = agency["clients"]
    if not n:
        lines.append("On these answers none of your clients' records count in a breach of unsecured health "
                     "information.")
        return "\n\n".join(lines + [f"{FIRM}, security team"])
    what = found["kinds"] if "," not in found["kinds"] else f"{found['downloads']} ({found['kinds']})"
    read = f"Downloads of your files counted: {what}, between {found['first']} and {found['last']} UTC."
    lines.append("\n".join([read] + [f"- {count} {words}" for count, words in found["paths"] if count]))
    lines.append(f"People counted, your clients whose records were reached or cannot be ruled out: {n}.")
    if assessment["level"] == "low":
        lines.append("On the four risk factors we recorded a low probability that the information was compromised, "
                     "so we do not treat this as a breach.")
    else:
        due = ["What follows for you, and the last day:",
               (f"- You tell your {n} clients by {_due(clocks['individuals'])}, without unreasonable delay; that "
                "date is the latest.")]
        hhs = clocks["hhs"]
        if hhs["annual_log"]:
            due.append(f"- You log it and report it to HHS (the US health department) with the year by {_due(hhs)}.")
        else:
            due.append(f"- You tell HHS (the US health department) with the clients by {_due(hhs)}.")
        if "media" in clocks:
            media = clocks["media"]["who"].split(" tells ", 1)[1]
            due.append(f"- You tell {media} by {_due(clocks['media'])}.")
        lines.append("\n".join(due))
        lines.append("The rule also asks us to identify to you each person counted (45 CFR 164.410(c)).")
    return "\n\n".join(lines + [f"{FIRM}, security team"])


def summary(facts, assessment):
    reads = rules.scope(actor.reached_reads(), facts)["reads"]
    lines = [
        f"From: {FIRM}, security team\nTo: the executives",
        f"{assessment['headline']}.",
        f"{_opening(None)} It counts as discovered on {report.day(assessment['discovered'])}.",
    ]
    lines += _answers(facts, assessment, None)
    lines.append("Who tells whom, and the last day:")
    for a in assessment["agencies"]:
        found = files([r for r in reads if r["agency"] == a["key"]])
        head = f"{a['name']}: {report.plural(a['clients'], 'client')} counted"
        if found["downloads"]:
            head += f", {report.plural(found['downloads'], 'download')} ({found['kinds']})" if "," in found["kinds"] \
                else f", downloads: {found['kinds']}"
        lines.append("\n".join([head] + [f"- {c['who']}: {_due(c)}" for c in a["clocks"]]))
    decide = ["which containment steps to take now", "who sends the agency letters"]
    if assessment["level"] == "low":
        decide.append("who signs the written record of the low probability finding")
    elif assessment["level"] == "none":
        decide.append("who keeps the written record of why this is not a breach")
    elif assessment["open_factors"]:
        decide.append("the answers to the four risk factors")
    lines.append("No containment step is recorded as taken; the replay on the page is a what-if.")
    lines.append(f"To decide: {'; '.join(decide)}. This is a work aid, not legal advice.")
    return "\n\n".join(lines)


def draft(kind, facts, agency_key=None):
    assessment = report.assess(facts)
    if kind == "summary":
        title, text = "Summary for the executives", summary(facts, assessment)
    else:
        title, text = f"Letter to {AGENCIES[agency_key]['name']}", letter(facts, assessment, agency_key)
    return {"title": title, "text": text,
            "label": "Written by code from the findings and your answers. A person reads it before it goes."}
