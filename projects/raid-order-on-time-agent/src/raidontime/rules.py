"""What a game API pull proves about an order, and whether the booked hours finish it in time."""
from datetime import UTC, datetime, timedelta

from .sample import RAIDS

WEEK = timedelta(days=7)
RESET = {"d2": datetime(2026, 12, 15, 17, tzinfo=UTC), "wow": datetime(2026, 12, 15, 15, tzinfo=UTC)}
GAME = {"d2": "Destiny 2", "wow": "World of Warcraft", "cod": "Call of Duty"}
API_ERRORS = {1665: "private", 5: "maintenance", 36: "throttled"}
MAX_ROWS = 500


class BadPull(ValueError):
    pass


def when(text) -> datetime:
    t = datetime.fromisoformat(text)
    return (t if t.tzinfo else t.replace(tzinfo=UTC)).astimezone(UTC)


def iso(t: datetime | None) -> str | None:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


def show(t: datetime) -> str:
    days = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    return f"{days[t.weekday()]} {t.day} {months[t.month - 1]} {t:%H:%M} UTC"


def week_of(game: str, t: datetime) -> datetime:
    return RESET[game] + (t - RESET[game]) // WEEK * WEEK


def api_error(body) -> str | None:
    code = body.get("ErrorCode", 1) if isinstance(body, dict) else 1
    if code == 1:
        return None
    return API_ERRORS.get(code, "refused") if isinstance(code, int) else "refused"


def _d2_rows(order, body):
    if "Response" in body:
        first = order["characters"][0]["id"] if order["characters"] else "?"
        body = {"characters": {first: body}, "reports": body.get("reports", {})}
    names = {c["id"]: c["name"] for c in order["characters"]}
    names = {"2305843009400000101": "Titan", "2305843009400000202": "Hunter", "2305843009400000303": "Warlock"} | names
    for who, reply in body["characters"].items():
        for a in reply["Response"].get("activities", []):
            start = when(a["period"])
            raid = a["activityDetails"]["referenceId"]
            instance = str(a["activityDetails"]["instanceId"])
            yield {"t": start, "id": instance, "char": who, "who": names.get(who, f"character {str(who)[-4:]}"),
                   "raid": raid, "what": RAIDS.get(raid, f"activity {raid}"),
                   "completed": a["values"]["completed"]["basic"]["value"] == 1,
                   "fresh": body.get("reports", {}).get(instance, {}).get("activityWasStartedFromBeginning")}


def _wow_rows(order, body):
    for r in body["current_period"]["best_runs"]:
        level, timed = r["keystone_level"], r["is_completed_within_time"]
        if not isinstance(level, int):
            raise TypeError
        at = datetime.fromtimestamp(r["completed_timestamp"] / 1000, UTC)
        name = str(r["dungeon"]["name"])
        yield {"t": at, "id": f"{name}{at}", "char": "", "who": "in time" if timed else "over time",
               "what": f"{name} +{level}", "completed": True, "level": level, "timed": timed}


def _cod_rows(order, body):
    for r in body["log"]:
        at, item = when(r["at"]), str(r["item"])
        yield {"t": at, "id": item, "char": "", "who": f"screenshot {r['screenshot']}", "what": item,
               "completed": True, "proof": r["screenshot"] == "checked"}


SHAPES = {
    "d2": (_d2_rows, "an activity history reply: Response.activities, each with period, activityDetails and values"),
    "wow": (_wow_rows, ("a Mythic+ profile reply: current_period.best_runs, each with dungeon, keystone_level, "
                        "completed_timestamp and is_completed_within_time")),
    "cod": (_cod_rows, "the pro's log: log, each with item, at and screenshot"),
}


def read_rows(order, body) -> list[dict]:
    reader, shape = SHAPES[order["game"]]
    try:
        rows = sorted(reader(order, body), key=lambda r: r["t"])
    except (LookupError, TypeError, ValueError, AttributeError, OverflowError, OSError) as e:
        raise BadPull(f"This is not {shape}.") from e
    if any(not 2014 <= r["t"].year <= 2040 for r in rows):
        raise BadPull("A run in this pull has a date outside 2014 to 2040.")
    if len(rows) > MAX_ROWS:
        raise BadPull(f"This pull has {len(rows)} rows. The limit is {MAX_ROWS}.")
    return rows


def count_rows(order, rows, now):
    """Marks each row, and returns the loot weeks already used and the rows nobody can judge."""
    game, placed, chars = order["game"], when(order["placed"]), {c["id"] for c in order["characters"]}
    vault_week = week_of(game, when(order["promised"]) - timedelta(seconds=1)) if order["this_reset"] else None
    seen, used, unknown = set(), set(), 0
    for r in rows:
        lock = (r["char"], week_of(game, r["t"])) if order["weekly_loot"] else None
        ours = r["completed"] and (game != "d2" or (r["raid"] == order["activity_id"] and r["char"] in chars))
        if r["id"] in seen:
            reason = "The same run, listed twice"
        elif r["t"] > now:
            reason = "Dated after the clock of this order"
        elif not r["completed"]:
            reason = "Not completed"
        elif game == "d2" and r["raid"] != order["activity_id"]:
            reason = f"Another raid: {r['what']}"
        elif game == "d2" and r["char"] not in chars:
            reason = f"Played on {r['who']}, and the order is for {' or '.join(c['name'] for c in order['characters'])}"
        elif lock and lock in used:
            reason = f"{r['who']} already had its loot clear in the week from {show(lock[1])}"
        elif vault_week and r["t"] < vault_week:
            reason = "Before this week's reset, so the vault no longer has it"
        elif r["t"] < placed:
            reason = "Played before the order was placed"
        elif order["from_start"] and r["fresh"] is None:
            reason, unknown = "No run report, so nobody can tell if it was played from the start", unknown + 1
        elif order["from_start"] and not r["fresh"]:
            reason = "Joined at a checkpoint, not from the start"
        elif order["min_key"] and r["level"] < order["min_key"]:
            reason = f"Below +{order['min_key']}"
        elif order["timed"] and not r["timed"]:
            reason = "Over time, and the order asks for in time"
        elif game == "cod" and not r["proof"]:
            reason = "No checked screenshot"
        else:
            reason = ""
        # Any completion takes the week's loot, also one that was played before this order.
        if ours and lock and r["id"] not in seen and r["t"] <= now:
            used.add(lock)
        seen.add(r["id"])
        r["reason"], r["counts"] = reason, not reason
    return used, unknown


def plan(order, count, used, sessions, start, end=None):
    """Runs back to back inside the booked hours. A character with a used loot week waits for the reset."""
    length, used, runs = timedelta(minutes=order["run_minutes"]), set(used), []
    free_at = start
    for a, b in sorted(sessions):
        t, b = max(a, free_at), min(b, end) if end else b
        while count + len(runs) < order["target"] and t + length <= b:
            who = None
            if order["weekly_loot"]:
                week = week_of(order["game"], t)
                who = next((c for c in order["characters"] if (c["id"], week) not in used), None)
                if who is None:
                    t = week + WEEK
                    continue
                used.add((who["id"], week))
            runs.append({"start": t, "end": t + length, "who": who["name"] if who else ""})
            t += length
        free_at = max(free_at, t)
    return runs, used


def assess(order) -> dict:
    now, promised, target = when(order["now"]), when(order["promised"]), order["target"]
    sessions = [(when(a), when(b)) for a, b in order["sessions"]]
    # Vault progress starts again at the reset, so a run after the promised time is worth nothing.
    limit = promised if order["this_reset"] else None

    good = next((p for p in reversed(order["pulls"]) if not api_error(p["body"])), None)
    error = api_error(order["pulls"][-1]["body"])
    seen_at = when(good["at"]) if good else None
    rows = read_rows(order, good["body"]) if good else []
    used, unknown = count_rows(order, rows, now)
    count = min(sum(r["counts"] for r in rows), target)

    played_since, later = plan(order, count, used, sessions, seen_at or when(order["placed"]), now)
    ceiling, why_open = count + unknown, []
    if unknown:
        why_open.append(f"{unknown} of the runs have no run report")
    if played_since or not good:
        ceiling = max(ceiling + len(played_since), order["pro_log"])
        why_open.append("the pro had booked hours since the last good pull" if good else "no pull has worked yet")
    if order["game"] == "wow" and order["pro_log"] > count:
        ceiling = max(ceiling, order["pro_log"])
        why_open.append("this feed lists the best run per dungeon, so a repeated dungeon does not show")
    ceiling = min(ceiling, target)

    def finish(n, locks):
        runs, _ = plan(order, n, locks, sessions, now, limit)
        return runs, (now if n >= target else runs[-1]["end"] if runs and n + len(runs) >= target else None)

    runs, end = finish(count, used)
    best = finish(ceiling, later)[1]
    if count >= target:
        status, end = "done", None
    elif end and end <= promised:
        status = "on_time"
    elif best and best <= promised:
        status = "cannot_confirm"
    else:
        status = "late"

    return {
        "status": status, "count": count, "target": target, "ceiling": ceiling, "raw": sum(r["completed"] for r in rows),
        "fit": sum(r["end"] <= promised for r in runs), "finish": iso(end), "promised": iso(promised), "now": iso(now), "why_open": why_open,
        "pull": {"error": error, "seen_at": iso(seen_at), "tried_at": iso(when(order["pulls"][-1]["at"]))},
        "next_reset": iso(week_of(order["game"], now) + WEEK) if order["game"] in RESET else None,
        "remedy": remedy(order, status, count, used, runs, now, promised, error),
        "rows": [{"at": iso(r["t"]), "what": r["what"], "who": r["who"], "counts": r["counts"], "reason": r["reason"]}
                 for r in rows],
        "runs": [{"start": iso(r["start"]), "end": iso(r["end"]), "who": r["who"]} for r in runs],
    }


def remedy(order, status, count, used, runs, now, promised, error) -> str:
    if status == "cannot_confirm":
        if error == "private":
            return "Ask the customer to open their activity history, then pull again."
        return "Pull again before anyone tells the customer a date."
    if status != "late":
        return ""
    need, minutes = order["target"] - count, order["run_minutes"]
    possible = plan(order, count, used, [(now, promised)], now)[0]
    if len(possible) >= need:
        more = need - sum(r["end"] <= promised for r in runs)
        text = f"Book time for {more} more run{'s' if more > 1 else ''} of {minutes} minutes"
        text += f"{' each' if more > 1 else ''} before {show(promised)}."
        first = possible[0]["start"]
        return text + (f" The loot opens again {show(first)}." if first > now else "")
    runs_text = f"{need} run{'s' if need > 1 else ''} of {minutes} minutes"
    if order["this_reset"]:
        return f"No extra hours help: {runs_text} cannot fit before the reset. Offer next week."
    open_end = [(now, now + WEEK * (need + 2) + timedelta(minutes=need * minutes))]
    earliest = plan(order, count, used, open_end, now)[0][-1]["end"]
    earliest = show(earliest) + (f" {earliest.year}" if earliest.year != promised.year else "")
    if promised <= now:
        return f"The promised time has passed. The earliest finish is {earliest}."
    why = ("the loot clear of this week is used on every character of the order" if order["weekly_loot"]
           else f"{runs_text} cannot fit")
    return f"No extra hours help before {show(promised)}: {why}. The earliest finish is {earliest}."
