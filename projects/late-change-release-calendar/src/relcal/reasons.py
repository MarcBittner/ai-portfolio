"""Why a release has its new date: once in the manager's words, once in words a client may read."""

from datetime import timedelta

from relcal.dates import freeze_on, in_window, short, span, workday_on_or_after

ONE = timedelta(days=1)
WORDS = ("no", "one", "two", "three", "four", "five", "six")


def weeks_text(weeks):
    return f"{WORDS[weeks]} week" + ("" if weeks == 1 else "s")


def start_cause(cal, release, placements):
    """What holds the start of the test: ('ready'|'waiting'|'system', the release that holds it or None)."""
    placed = placements[release.key]
    if placed.start is None or release.test_started:
        return "ready", None
    for key in release.waits_for:
        if placed.start == workday_on_or_after(placements[key].go + ONE, cal.holidays):
            return "waiting", cal.release(key)
    if placed.start == workday_on_or_after(max(release.ready, cal.today), cal.holidays):
        return "ready", None
    before = [(p.end, k) for k, p in placements.items() if p.end and p.end < placed.start]
    return "system", cal.release(max(before)[1]) if before else None


def blocked_nights(cal, release, placements):
    """Window nights between the end of the test and the chosen night that a freeze or a holiday took."""
    placed = placements[release.key]
    client = cal.clients[release.client]
    after = [placements[k].go + ONE for k in release.waits_for]
    day = max([release.old_date, cal.today] + after + ([placed.end + ONE] if placed.end else []))
    taken = []
    while day < placed.go:
        if in_window(client, day):
            freeze = freeze_on(client, day, cal.holidays)
            taken.append((day, freeze))
        day += ONE
    return taken


def for_manager(cal, release, placements, weeks):
    placed = placements[release.key]
    if release.went_live:
        return "Already live."
    cause, other = start_cause(cal, release, placements)
    parts = []
    if release.shared and weeks and not release.test_started:
        parts.append(f"the {cal.shared_change} arrives {weeks_text(weeks)} late")
    if cause == "waiting":
        parts.append(f"waits for {other.name} to be live on {short(placements[other.key].go)}")
    elif cause == "system" and other:
        parts.append(f"waits for the test system until {short(placed.start)}, because {other.name} needs it first")
    if placed.go == release.old_date:
        if placed.start and parts:
            return (f"Keeps its night: it had days to spare. It tests {span(placed.start, placed.end)}; "
                    + "; ".join(parts) + ".")
        return "Keeps its night: nothing in its way has changed."
    if placed.end:
        parts.append(f"tests {span(placed.start, placed.end)}")
    for day, freeze in blocked_nights(cal, release, placements):
        parts.append(f"{short(day)} is in {release.client}'s freeze (no going live) {span(*freeze)}" if freeze
                     else f"{short(day)} is a holiday")
    text = "; ".join(parts) + f". Next night in its window: {short(placed.go)}."
    return text[0].upper() + text[1:]


def for_client(cal, release, placements, weeks):
    """Approved sentences only. Nothing here may carry the name of another release, client or team."""
    placed = placements[release.key]
    cause, _ = start_cause(cal, release, placements)
    lines = []
    if release.shared and weeks and not release.test_started:
        lines.append(f"A change that is part of your release arrives {weeks_text(weeks)} later than planned.")
    if cause == "waiting":
        lines.append("Your release builds on a shared change that goes live later than planned, so your testing "
                     f"can start on {short(placed.start)}.")
    elif cause == "system":
        lines.append(f"The shared test system is free for your release from {short(placed.start)}.")
    for day, freeze in blocked_nights(cal, release, placements):
        lines.append(f"{short(day)} falls in your freeze ({span(*freeze)}), when nothing goes live." if freeze
                     else f"{short(day)} is a holiday, so nothing goes live that night.")
    lines.append(f"{short(placed.go)} is the night in your change window that fits.")
    return lines
