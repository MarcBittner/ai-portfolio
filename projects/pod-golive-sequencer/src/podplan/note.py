"""The status note, written from the computed plan and nothing else."""
from datetime import date


def say(day):
    d = date.fromisoformat(day)
    return f"{d:%A} {d.day} {d:%B}"


def _days(n):
    return f"{n} working day{'' if n == 1 else 's'}"


def write_note(plan, now, moves_in_words, latest):
    feeds = {f["id"]: f for f in plan["feeds"]}
    impls = now["implementations"].values()
    lines = [f"Status on {say(plan['today'])}", ""]
    for i in impls:
        if i["days_late"]:
            lines.append(f"{i['name']}: go-live moves from {say(i['promised'])} to {say(i['forecast'])}, "
                         f"{_days(i['days_late'])} late.")
            cause = _cause(now, i, feeds, plan["today"])
            if cause:
                lines.append(f"  Cause: {cause}")
        else:
            lines.append(f"{i['name']}: go-live on {say(i['promised'])} holds, with "
                         f"{_days(i['spare_days']) if i['spare_days'] else 'no working day'} spare.")
        left = round(i["sow_hours"] - i["forecast_hours"], 2)
        lines.append(f"  Hours: {i['forecast_hours']:g} forecast against {i['sow_hours']:g} in the SOW "
                     f"({abs(left):g} {'left' if left >= 0 else 'over'}).")
    if moves_in_words:
        lines += ["", "Changed in the plan:"] + [f"- {w}" for w in moves_in_words]
    due = [f"- {feeds[k]['name']}: a correct file by {say(d)} keeps every go-live date{', if the other files come as planned' if len(latest) > 1 else ''}."
           for k, d in latest.items() if d]
    if due:
        lines += ["", "Needed from partners:"] + due
    asks = []
    for i in impls:
        if i["left_out"]:
            asks.append(f"- {i['name']}: change request to leave {', '.join(i['left_out'])} out of the first release.")
        if i["hours_over"]:
            asks.append(f"- {i['name']}: change request for {i['hours_over']:g} hours over the SOW.")
        if i["days_late"]:
            asks.append(f"- {i['name']}: agree the new date with the customer, or another way out.")
    if asks:
        lines += ["", "Needed from you:"] + asks
    return "\n".join(lines)


def _cause(now, impl, feeds, today):
    first = now["tasks"][impl["chain"][0]]
    held = first["held_by"]
    if held and held["kind"] == "feed":
        f = feeds[held["feed"]]
        state = "was rejected" if f["state"] == "rejected" else "has not arrived"
        if f["expected"] <= today:
            return f"{f['name']} {state} and was due {say(f['expected'])}. The plan counts on the next working day."
        return f"{f['name']} {state}, next one expected {say(f['expected'])}."
    return f"the work from \"{first['name']}\" to \"{now['tasks'][impl['chain'][-1]]['name']}\" does not fit before the date."
