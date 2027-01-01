"""The one page for executives, built by code from the figures. Each figure names its records."""
from .records import clock, line, start_minute
from .rules import MIN_FAILED, TRIED_WITHIN_DAYS
from .services import SERVICES, is_bad

WINDOW_WORDS = {"5m": "5 minutes", "30m": "30 minutes", "1h": "hour", "6h": "6 hours", "3d": "3 days"}


def promise(name: str) -> str:
    spec = SERVICES[name]
    per_100 = f"{spec['target'] * 100:g}"
    seconds = spec["limit_ms"] / 1000
    return (f"{per_100} of 100 {spec['noun']} answered without error within {seconds:g} "
            f"second{'' if seconds == 1 else 's'}, over 30 days")


def hours_words(state: dict) -> str:
    if state["left"] <= 0:
        return "already used up"
    hours = state["hours_left"]
    if hours is None or hours > 720:
        return "more than 30 days"
    return f"{hours:.1f} hours" if hours < 10 else f"{hours:.0f} hours"


def state_of(result: dict, name: str) -> dict:
    return next(s for s in result["services"] if s["name"] == name)


def facts_for(case: dict, result: dict) -> dict:
    head = state_of(result, result["headline"])
    portal = state_of(result, "portal")
    origin = result["origin"]
    start = start_minute(case)
    facts = {
        "half hour": case.get("label", case["start"]),
        "starts at": clock(start, 0)[:5],
        "incident": "yes" if result["incident"] else "no",
        "promise": promise(head["name"]),
        "time until this month's allowance of failures is used up": hours_words(head),
        "portal pages that failed or were too slow in this half hour": f"{portal['bad_now']:,}",
        "portal pages in this half hour": f"{portal['requests_now']:,}",
        ("trouble starts in" if result["incident"] or result["ticket"] else "the brief trouble was in"):
            SERVICES[origin]["title"] if origin else "no single service",
        "owner": SERVICES[origin]["owner"] if origin else "none",
        "call chain": " calls ".join(SERVICES[n]["title"] for n in result["path"]) or "none",
    }
    return facts


def report(case: dict, result: dict) -> list:
    """Paragraphs of text pieces; a piece with a "fig" key opens the records behind it."""
    head = state_of(result, result["headline"])
    portal = state_of(result, "portal")
    name = head["name"]
    origin = result["origin"]

    def fig(key, text):
        return {"fig": key, "text": str(text)}

    seen = ["In this half hour ", fig("portal_bad", f"{portal['bad_now']:,}"), " of ",
            fig("portal_all", f"{portal['requests_now']:,}"), " portal pages failed or took too long."]
    if result["incident"]:
        first = ["This is an incident. Start working on it now."]
    elif result["ticket"]:
        first = ["This is not an incident. Nobody needs waking. Open a ticket for working hours."]
    else:
        first = ["This is not an incident. Nobody needs waking."]
    out = [first, seen]
    if result["incident"] or result["ticket"]:
        out.append(["The promise at risk: " + promise(name) + ". At the present rate this month's allowance of "
                    "failures lasts ", fig("budget", hours_words(head)), "."])
    else:
        out.append(["The promise closest to its limit: " + promise(name) + ". Its allowance of failures lasts ",
                    fig("budget", hours_words(head)), " at the present rate."])
        quieted = [(s, p) for s in result["services"] for p in s["pairs"]
                   if p["severity"] == "page" and p["long_burn"] > p["threshold"]]
        if quieted:
            s, p = max(quieted, key=lambda q: q[1]["long_burn"])
            title = SERVICES[s["name"]]["title"]
            if p["short_burn"] <= p["threshold"]:
                why = ("It is over: the last " + WINDOW_WORDS[p["short"]] + " are back under the limit, so "
                       "nobody is woken.")
            elif p["long_bad"] >= MIN_FAILED:
                why = "It is over: the last 5 minutes are back inside the promise, so nobody is woken."
            else:
                why = f"Fewer than {MIN_FAILED} requests failed, too few to wake anyone."
            out.append([f"The last {WINDOW_WORDS[p['long']]} of {title} looks bad, with ",
                        fig("quiet", f"{p['long_bad']:,}"), " failed requests. " + why])
    others = [n for n in result["paging"] if n != name]
    if others:
        out.append(["Also breaking: " + "; ".join(
            f"{SERVICES[n]['title']} ({hours_words(state_of(result, n))} left)" for n in others) + "."])
    if origin and (result["incident"] or result["ticket"]):
        row = next(r for r in result["own"] if r["name"] == origin)
        chain = " calls ".join(SERVICES[n]["title"] for n in result["path"])
        out.append([f"It starts in {SERVICES[origin]['title']}, owned by the {SERVICES[origin]['owner']}: ",
                    fig("origin", f"{row['own_bad']:,}"),
                    (" requests failed or were slow there by its own doing. "
                     "A week before at this hour the share was "), f"{100 * row['share_before']:.1f}",
                    " of 100; now it is ", fig("origin", f"{100 * row['share']:.1f}"), " of 100."])
        if len(result["path"]) > 1:
            out.append(["Advisors feel it through this chain: " + chain + "."])
    return out


def figures(data, result: dict) -> dict:
    """key -> (what the records are, the matching lines)."""
    head = result["headline"]
    bad_portal = [r for r in data.records if r.service == "portal" and is_bad("portal", r.status, r.ms)]
    quiet = []
    loud = [(s, p) for s in result["services"] for p in s["pairs"]
            if p["severity"] == "page" and p["long_burn"] > p["threshold"]]
    if loud:
        name = max(loud, key=lambda q: q[1]["long_burn"])[0]["name"]
        quiet = [r for r in data.records if r.service == name and is_bad(name, r.status, r.ms)]
    daily = []
    buckets = data.history[head]
    for day in range(30):
        part = buckets[day * 288:(day + 1) * 288]
        daily.append(f"day {day + 1:2d}: {sum(t for t, _ in part):>9,} requests, "
                     f"{sum(b for _, b in part):>7,} not good")
    state = state_of(result, head)
    budget = [f"allowed to fail in 30 days: {state['allowed']:,.0f}", f"failed so far: {state['bad_30d']:,}",
              f"left: {max(state['left'], 0):,.0f}",
              f"failing now, per hour (last 15 minutes): {state['bad_per_hour']:,}", ""] + daily

    def lines(records):
        return [line(data.start_minute, r) for r in records]

    return {
        "portal_bad": ("Portal pages that failed or were too slow", lines(bad_portal)),
        "portal_all": ("All portal pages in this half hour",
                       lines([r for r in data.records if r.service == "portal"])),
        "origin": ("Requests bad by the service's own doing", lines(result["own_bad"])),
        "quiet": ("Requests that failed or were too slow", lines(quiet)),
        "budget": ((f"The allowance for {SERVICES[head]['title']}. Older days are kept as totals, not lines; "
                    "the last half hour is counted from the records"), budget),
        "chain": ("One request, followed down the chain", lines(result["example"])),
    }


__all__ = ["TRIED_WITHIN_DAYS", "facts_for", "figures", "hours_words", "promise", "report"]
