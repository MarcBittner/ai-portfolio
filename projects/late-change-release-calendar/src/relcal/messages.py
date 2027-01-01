"""The note to one client, written from approved sentences. No model writes any of it."""

from relcal.dates import add_workdays, short, workday_on_or_after
from relcal.reasons import for_client


def message(cal, release, placements, weeks, state, decide_by):
    placed = placements[release.key]
    missed = placed.go > release.contract
    at_risk = missed or state == "no-go"
    lines = [f"Subject: {release.name}: a new date for going live", "", f"Hello {release.client} team,", ""]
    lines.append(f"{release.name} was planned to go live on the night of {short(release.old_date)}.")
    if at_risk:
        lines.append(f"The date we are now working to is {short(placed.go)}. It is not confirmed yet.")
    else:
        lines.append(f"The new date is the night of {short(placed.go)}.")
    if missed:
        lines.append(f"This is after the agreed date of {short(release.contract)}. We cannot keep that date as "
                     "things stand and want to decide with you what to do.")
    if state == "no-go":
        lines.append("One readiness item of your release is still open. We will tell you by "
                     f"{short(decide_by)} whether the date holds.")
    lines += ["", "Why:"] + [f"- {line}" for line in for_client(cal, release, placements, weeks)]
    lines += ["", "What we need from you:"]
    if release.accepted or release.test_finished:
        lines.append("- Nothing for testing: your release has already been tested.")
    else:
        first_acceptance = add_workdays(placed.start, release.system_days, cal.holidays)
        first_acceptance = workday_on_or_after(first_acceptance.fromordinal(first_acceptance.toordinal() + 1),
                                               cal.holidays)
        lines.append(f"- Please run your acceptance test from {short(first_acceptance)} and accept it by "
                     f"{short(placed.end)}.")
    lines += ["", "Questions: the release manager for your account answers them.", "", "Release management"]
    return "\n".join(lines)


def no_message(release, placements, state, decide_by):
    text = "No message needed: the date has not changed."
    if state == "no-go":
        text += f" The open item is yours to settle by {short(decide_by)}."
    return text
