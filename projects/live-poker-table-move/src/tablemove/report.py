"""The words of the result, each figure taken from the run."""

from . import evening, release
from .plan import LIMIT

NAMES = {"between": "Between two hands", "break": "At the next break", "now": "Right now"}


def time_of_day(seconds):
    hour, rest = divmod(int(seconds), 3600)
    return f"{hour % 12 or 12}:{rest // 60:02d} {'AM' if hour < 12 else 'PM'}"


def duration(seconds):
    minutes, rest = divmod(round(seconds), 60)
    if not minutes:
        return f"{rest} seconds"
    return f"{minutes} minute{'s' if minutes > 1 else ''} {rest} seconds"


def sentence(r):
    n, wait = r["tables_moved"], f"{r['wait_after']} seconds after a click instead of {r['wait_before']}"
    lost = f"{r['hands_lost']} hands lost"
    if r["choice"] == "between":
        return (f"Move {n} tables between two hands: done in {duration(r['seconds_to_move'])}, {lost}, "
                f"and players wait {wait}. Until their table had moved, {r['slow_clicks']:,} clicks still waited "
                f"more than 2 seconds.")
    if r["choice"] == "now":
        return (f"Move {n} tables right now: done in {duration(r['seconds_to_move'])}, {lost}, "
                f"and players wait {wait}. {r['held_clicks']} clicks were held while their table moved, "
                f"the longest {r['longest_held']} seconds from click to answer.")
    return (f"Move {n} tables at the {time_of_day(r['press'])} break: done by {time_of_day(r['done'] + 59)}, {lost}, "
            f"but from 8:40 PM until then {r['slow_clicks']:,} clicks wait longer than 2 seconds.")


def comparison(saved):
    """Why the page starts with the choice it starts with."""
    c, best = saved["choices"], saved["best"]
    figures = (f"{c['now']['slow_clicks']:,} right now, {c['between']['slow_clicks']:,} between two hands, "
               f"{c['break']['slow_clicks']:,} at the break")
    text = f"Clicks that waited over 2 seconds from 8:40 PM on: {figures}."
    if best == "now":
        text += (f" Right now does best by that count, so the page starts with it. It is also the only one that "
                 f"holds clicks: {c['now']['held_clicks']}, the longest for {c['now']['longest_held']} seconds.")
    else:
        text += f" {NAMES[best]} does best by that count, so the page starts with it."
    return text


def release_line():
    tables = evening.tables_of_the_evening()
    # Clicks per second of an average table, and so the tables three servers carry under the limit.
    pace = sum(1 / think for _, _, think in tables.values()) / len(tables)
    carry = int(3 * LIMIT / (pace * sum(evening.SERVICE) / 2))
    day, hour = release.first_quiet_hour(carry * 9)
    return (f"The new version of the table software stays out tonight. First hour when three servers can carry "
            f"everybody and no tournament is running: {day}, {release.said(hour)}.")


def leader_lines(r):
    act = "Next Sunday, act when players on one server wait more than 2 seconds after a click for 2 minutes."
    press = (
        f"Press \u201cMove the tables\u201d with \u201c{NAMES[r['choice']]}\u201d; in rehearsal it moved "
        f"{r['tables_moved']} tables in {duration(r['seconds_to_move'])}."
    )
    check = (
        f"Before you call it done, read two figures: the wait after a click (under 2 seconds; rehearsal: "
        f"{r['wait_after']}) and chips in play (counted must equal bought in; rehearsal: "
        f"{r['after']['chips_counted']:,} of {r['after']['chips_expected']:,})."
    )
    return [act, press, check]
