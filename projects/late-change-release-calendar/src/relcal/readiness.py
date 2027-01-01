"""The six things a go needs. Each is met, fails, or is not yet due; a day that has not come is never a failure."""

from relcal.dates import night_hours, short, workday_before

MET, FAILS, NOT_DUE = "met", "fails", "not yet due"


def _item(label, source, state, note, due=None):
    return {"label": label, "source": source, "state": state, "note": note, "due": short(due) if due else ""}


def _by(today, due):
    return NOT_DUE if today <= due else FAILS


def _hours(value):
    return f"{value:g} hour" if value == 1 else f"{value:g} hours"


def way_back(cal, release, go):
    label, source = "A way back that fits the night", "ServiceNow backout_plan and three added hour columns"
    if not release.backout_plan.strip():
        return _item(label, source, FAILS, "No way back is written down.")
    total = release.install_hours + release.check_hours + release.backout_hours
    night = night_hours(cal.clients[release.client], go)
    note = (f"{_hours(release.install_hours)} to install + {_hours(release.check_hours)} to check + "
            f"{_hours(release.backout_hours)} to go back = {_hours(total)}. The night of {short(go)} has "
            f"{_hours(night)}.")
    client = cal.clients[release.client]
    if night < (client.end_hour - client.start_hour) % 24:
        note += " The clock jumps forward that night, so it is one hour shorter."
    if release.rehearsed:
        note += f" Rehearsed {short(release.rehearsed)}."
    else:
        note += f" This way back was never rehearsed, lies with the {release.backout_owner}."
    return _item(label, source, MET if total <= night else FAILS, note)


def checks(cal, release, placed, placements):
    today = cal.today
    test_end = release.test_finished or placed.end or today
    items = []
    if release.test_finished:
        items.append(_item("Test finished", "Jira: Test finished", MET, f"Finished {short(release.test_finished)}."))
    else:
        items.append(_item("Test finished", "Jira: Test finished", _by(today, test_end),
                           f"Test ends {short(test_end)}.", test_end))
    if release.accepted:
        items.append(_item("Client has accepted", "Jira: Client accepted", MET, f"Accepted {short(release.accepted)}."))
    else:
        items.append(_item("Client has accepted", "Jira: Client accepted", _by(today, test_end),
                           f"Due {short(test_end)}.", test_end))
    open_severe = [k for k, priority, status in release.defects if priority in ("Highest", "High") and status != "Done"]
    label, source = "No open defect of severity 1 or 2", "Jira: Priority Highest or High, Status"
    listed = f"Open now: {len(open_severe)}." if open_severe else "None open."
    if release.test_finished:
        items.append(_item(label, source, FAILS if open_severe else MET, listed))
    else:
        state = _by(today, test_end)
        if state == FAILS and not open_severe:
            state = MET
        items.append(_item(label, source, state, f"{listed} Counted when the test ends.", test_end))
    label, source = "Change board has approved", "ServiceNow approval"
    board_day = workday_before(placed.go, cal.holidays, 2)
    if not release.cab_required:
        items.append(_item(label, source, MET, "No approval needed for this change."))
    elif release.approval == "approved":
        items.append(_item(label, source, MET, "Approved."))
    else:
        state = FAILS if release.approval == "rejected" else _by(today, board_day)
        items.append(_item(label, source, state, f"Now: {release.approval}. Needed by {short(board_day)}.", board_day))
    label, source = "The changes it waits for are live", "Jira: is blocked by"
    waiting = [cal.release(k) for k in release.waits_for if not cal.release(k).went_live]
    if not waiting:
        items.append(_item(label, source, MET, "Waits for nothing that is not live."))
    else:
        when = max(placements[r.key].go for r in waiting)
        names = " and ".join(r.name for r in waiting)
        items.append(_item(label, source, _by(today, when), f"{names} goes live {short(when)}.", when))
    items.append(way_back(cal, release, placed.go))
    return items


def state_of(release, items):
    if release.went_live:
        return "live"
    if any(i["state"] == FAILS for i in items):
        return "no-go"
    if all(i["state"] == MET for i in items):
        return "go"
    return NOT_DUE
