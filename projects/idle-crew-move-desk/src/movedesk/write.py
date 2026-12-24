"""Turns a move into calendar changes and a crew message, and refuses to overwrite a newer calendar."""
from .check import plural, short
from .tables import read_table


class Conflict(Exception):
    def __init__(self, changed):
        super().__init__("The calendar changed after it was read.")
        self.changed = changed


def changes(move, planner, data, wd):
    """The calendar rows this move touches, with the version each had when the plan was made."""
    crew = planner.crews[move.crew]
    out = []
    if crew.current:
        last = max(wd.day(crew.free - 1), crew.current["start"])
        if last != crew.current["end"]:
            out.append(_change(crew.current, end=last))
    legs = {leg.job: leg for leg in move.run.legs}
    if move.kind == "book":
        leg = legs[move.job]
        out.append({"event": f"{move.job}-{move.crew}".replace(" ", "")[:60], "version": None, "from": None,
                    "to": {"crew": move.crew, "job": move.job, "start": wd.day(leg.start), "end": wd.day(leg.end)}})
    elif move.kind == "take":
        event = planner.crews[move.donor].upcoming[0]
        leg = legs[move.job]
        out.append(_change(event, crew=move.crew, start=wd.day(leg.start), end=wd.day(leg.end)))
    for e in crew.upcoming:
        leg = legs[e["job"]]
        if move.kind == "pull" or leg.start > wd.index(e["start"]):
            out.append(_change(e, start=wd.day(leg.start), end=wd.day(leg.end)))
    return [c for c in out if c["from"] != c["to"]]


def _change(event, **new):
    was = {k: event[k] for k in ("crew", "job", "start", "end")}
    return {"event": event["event"], "version": event["version"], "from": was, "to": was | new}


def write(changed, live_text, read_rows, crews):
    """Writes all rows or none. A row that is newer than the plan, or a new booking for the same crew, stops it."""
    live = {r["event"]: r for r in read_table("calendar", live_text)}
    known = {r["event"]: r["version"] for r in read_rows}
    newer = []
    for c in changed:
        row = live.get(c["event"])
        if c["version"] is None:
            if row or any(r["job"] == c["to"]["job"] for r in live.values()):
                newer.append({"event": c["event"], "what": f"{c['to']['job']} has been booked by somebody else."})
        elif row is None:
            newer.append({"event": c["event"], "what": "The booking was deleted."})
        elif row["version"] != c["version"]:
            newer.append({"event": c["event"], "what": f"Now {row['crew']}, {short(row['start'])} to {short(row['end'])}. "
                          f"You read {c['from']['crew']}, {short(c['from']['start'])} to {short(c['from']['end'])}."})
    for r in live.values():
        if r["event"] not in known and r["crew"] in crews and not any(n["event"] == r["event"] for n in newer):
            newer.append({"event": r["event"], "what": f"New booking for {r['crew']} from {short(r['start'])}."})
    if newer:
        raise Conflict(newer)
    for c in changed:
        live[c["event"]] = {"event": c["event"], **c["to"], "version": (c["version"] or 0) + 1}
    return list(live.values())


def message(move, data, wd, changed):
    """The post for the crew's channel, as a Teams Adaptive Card, with a key that names this exact change."""
    job, leg = data.jobs[move.job], move.leg
    haul = f"Load out {short(wd.day(leg.haul.start))}, about {leg.miles:,.0f} road miles." if leg.haul else "Same site, no haul."
    lines = [f"Next job: {job['name']}{', ' + job['state'] if job['state'] else ''}.", haul,
             f"Crush from {short(wd.day(leg.start))}, planned to {short(wd.day(leg.end))}."]
    key = f"{move.crew}|{move.job}|{wd.day(leg.start)}|" + ",".join(f"{c['event']}.{c['version'] or 0}" for c in changed)
    card = {"type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "version": "1.4", "body": [
        {"type": "TextBlock", "text": f"{move.crew}: your next move", "weight": "Bolder", "size": "Medium", "wrap": True},
        *({"type": "TextBlock", "text": t, "wrap": True, "spacing": "Small"} for t in lines)]}
    return {"key": key, "to": move.crew, "text": " ".join(lines), "card": card}


def messages(move, planner, data, wd, changed):
    """The post for the crew that moves, and one for the crew that loses the job, if there is one."""
    out = [message(move, data, wd, changed)]
    if move.donor:
        donor = planner.crews[move.donor]
        text = f"{move.crew} takes your next job, {data.jobs[move.job]['name']}."
        if donor.current and donor.free:
            text += f" Stay at {data.jobs[donor.job]['name']} until it is done, planned for {short(wd.day(donor.free - 1))}."
        later = donor.upcoming[1:]
        text += (f" After that: {data.jobs[later[0]['job']]['name']}, booked from {short(later[0]['start'])}." if later
                 else " No job is booked for you after that yet.")
        out.append({"key": f"{donor.name}|gives|" + out[0]["key"], "to": donor.name, "text": text})
    return out


def post(channel, note, fault):
    """Posts once per key. With the fault on, the post arrives but the answer is lost, as after a timeout."""
    if any(p["key"] == note["key"] for p in channel):
        return channel, "already"
    channel = [*channel, {"key": note["key"], "to": note["to"], "text": note["text"]}]
    return channel, "no-answer" if fault else "posted"


def other_edit(live_text, event, wd):
    """What a dispatcher does in the calendar while the plan is on the screen: moves one booking by two days."""
    rows = {r["event"]: r for r in read_table("calendar", live_text)}
    if event not in rows:
        return None
    r = rows[event]
    was = short(r["start"]), short(r["end"])
    later = [wd.day(wd.index(d) + 2) for d in (r["start"], r["end"])]
    r["start"] = later[0] if wd.index(r["start"]) > 0 else r["start"]
    r["end"] = later[1]
    r["version"] += 1
    return list(rows.values()), (f"A dispatcher moved {r['job']} for {r['crew']}: it was {was[0]} to {was[1]}, "
                                 f"now {short(r['start'])} to {short(r['end'])}.")


def briefing(crews, plan, data, wd, cfg, standing):
    """The morning message for the operations channel."""
    lines = ["No crew is standing."]
    if standing:
        lines = [f"{plural(len(standing), 'crew')} standing, ${len(standing) * cfg.idle_cost:,.0f} a day: "
                 + ", ".join(c.name for c in standing) + "."]
    for m in plan["moves"]:
        when = short(wd.day(m.leg.haul.start)) if m.leg.haul else short(wd.day(m.leg.start))
        lines.append(f"Move {when}: {m.crew} to {data.jobs[m.job]['name']}, saves ${m.value:,.0f}.")
    lines += [f"Call {c.name}: {c.call}" for c in crews if c.call]
    return {"type": "AdaptiveCard", "$schema": "http://adaptivecards.io/schemas/adaptive-card.json", "version": "1.4", "body": [
        {"type": "TextBlock", "text": f"Crews, {short(cfg.today)}", "weight": "Bolder", "size": "Medium"},
        *({"type": "TextBlock", "text": t, "wrap": True, "spacing": "Small"} for t in lines)]}
