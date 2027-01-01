"""A second look at a finished calendar. Written apart from the planner on purpose: it has its own date rules."""

from datetime import timedelta


def _working(cal, day):
    return day.isoweekday() <= 5 and day not in cal.holidays


def _frozen(cal, client, day):
    for first, last in client.freezes:
        if not (day < first or day > last):
            return True
    if client.month_end_freeze:
        later_in_month = 0
        probe = day + timedelta(days=1)
        while probe.month == day.month:
            later_in_month += _working(cal, probe)
            probe += timedelta(days=1)
        # Frozen from the third working day before the end of the month onwards.
        return later_in_month < 2 or (later_in_month == 2 and _working(cal, day))
    return False


def _stretch(cal, start, end):
    return [start + timedelta(days=n) for n in range((end - start).days + 1)
            if _working(cal, start + timedelta(days=n))]


def check(cal, result):
    """Every broken rule as a sentence; an empty list means the calendar holds."""
    faults = []
    booked = {}
    for release in cal.releases:
        placed = result.placements.get(release.key)
        if placed is None:
            faults.append(f"{release.name} is missing from the calendar.")
            continue
        if release.went_live:
            if placed.go != release.went_live:
                faults.append(f"{release.name} is live and was moved.")
            continue
        client = cal.clients[release.client]
        if placed.go.weekday() != client.weekday or (client.nth and (placed.go.day + 6) // 7 != client.nth):
            faults.append(f"{release.name} goes live outside the change window.")
        if placed.go in cal.holidays:
            faults.append(f"{release.name} goes live on a holiday.")
        if _frozen(cal, client, placed.go):
            faults.append(f"{release.name} goes live in a freeze.")
        if placed.go < release.old_date:
            faults.append(f"{release.name} goes live earlier than announced.")
        for key in release.waits_for:
            other = result.placements.get(key)
            if other is None or placed.go <= other.go:
                faults.append(f"{release.name} goes live before the change it waits for.")
        if release.test_finished:
            continue
        if placed.start is None or placed.end is None:
            faults.append(f"{release.name} has no test days.")
            continue
        days = _stretch(cal, placed.start, placed.end)
        if len(days) != release.system_days + release.acceptance_days:
            faults.append(f"{release.name} has {len(days)} test days, not the number it needs.")
        if release.test_started:
            if placed.start != release.test_started:
                faults.append(f"{release.name} was torn out of the test system.")
        else:
            if placed.start < release.ready or placed.start < cal.today:
                faults.append(f"{release.name} starts testing before it is ready.")
            for key in release.waits_for:
                other = result.placements.get(key)
                if other is None or placed.start <= other.go:
                    faults.append(f"{release.name} starts testing before the change it waits for is live.")
        if placed.go <= placed.end:
            faults.append(f"{release.name} goes live before its test has ended.")
        for day in days:
            if day in booked:
                faults.append(f"The test system holds two releases on {day}: {booked[day]} and {release.name}.")
                break
            booked[day] = release.name
    return faults
