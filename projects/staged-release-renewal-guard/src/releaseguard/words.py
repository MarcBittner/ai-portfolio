"""Plain words for a decision, shared by the page and the command."""

PLATFORM = {"android": "Android", "ios": "iOS", "web": "web"}
LABEL = {
    "renewals": "Due renewals that were paid",
    "cancellations": "Subscribers who canceled",
    "crash_free": "App opens without a crash",
    "trials": "Non-subscribers who started a trial",
    "first_payments": "Non-subscribers who paid",
}
HARM = {"renewals": "renewals fell", "cancellations": "cancellations rose", "crash_free": "crashes rose"}
UNIT = {
    "renewals": "subscribers who reach their renewal day",
    "cancellations": "subscribers",
    "crash_free": "users",
}
HALT = {
    "android": "Stop sending it to more phones (halt the release in Google Play's console). Phones that "
               "already have it keep it, so send a fix.",
    "ios": "Pause the phased release in App Store Connect. Phones that have it keep it, and people can "
           "still download it by hand. Send a fix.",
    "web": "Send all visitors back to the old version. A page that is already open changes at its next load.",
}


def points(value: float) -> str:
    return f"{abs(value) * 100:.1f}"


def sureness(name: str, m: dict) -> str:
    """How sure we are, in plain words, from the always-valid interval."""
    if m["state"] == "open" and min(m["units_new"], m["units_old"]) < 200:
        return "too few users to say"
    # For cancellations a loss means the rate went up.
    rose, fell = ("fell", "rose") if name == "cancellations" else ("rose", "fell")
    if m["state"] == "harm":
        return f"sure: {fell} by more than you accept"
    if m["high"] < 0:
        tail = ", within what you accept" if m["state"] == "safe" else ", size not clear yet"
        return f"sure it {fell}{tail}"
    if m["low"] > 0:
        return f"sure it {rose}"
    if m["state"] == "safe":
        return "sure: within what you accept"
    return "not sure yet"


def headline(release: str, d: dict) -> str:
    name = PLATFORM[release]
    if d["verdict"] == "stop":
        return f"Stop the {name} update: {HARM[d['blocker']]}."
    if d["verdict"] == "go":
        return f"Give the {name} update to everyone."
    if d["blocker"] == "split":
        return "Wait: the two groups are the wrong size."
    m = d["metrics"][d["blocker"]]
    return "Wait: not enough users yet." if d["more"]["units"] or not m["units_new"] else "Wait: too close to call."


def reason(d: dict, margin: int) -> str:
    if d["blocker"] == "split":
        s = d["split"]
        return (f"{s['set']}% of users were meant to get the new version and {s['seen']}% did, "
                "so the two groups cannot be compared.")
    if d["verdict"] == "go":
        return "All three protected figures are sure to be no worse than the fall you accept."
    name = d["blocker"]
    m = d["metrics"][name]
    allowed = f"{m['margin'] * 100:.3g}"
    unit = "point" if allowed == "1" else "points"
    if d["verdict"] == "stop":
        return (f"{LABEL[name]}: sure to be worse by more than the {allowed} {unit} you accept "
                f"(sure since day {d['decided_on']}).")
    return f"{LABEL[name]}: we cannot yet rule out a fall larger than the {allowed} {unit} you accept."


def next_step(release: str, d: dict, share: int) -> str:
    if d["verdict"] == "stop":
        return "Next: " + HALT[release]
    if d["verdict"] == "go":
        return "Next: release to all users and send the next change."
    if d["blocker"] == "split":
        return "Next: fix how users are put into the two groups, then start the count again."
    more = d["more"]
    if more["units"] is None:
        return "Next: the fall sits right at your limit. More users will not settle it; decide on the limit."
    amount = f"About {more['units']:,} more" if more["units"] >= 20 else "Only a few more"
    need = f"{amount} {UNIT[more['metric']]} are needed on the new version"
    if more["if_equal"]:
        need += ", if both versions do equally well"
    if more["days"] is None:
        return f"Next: wait. {need}."
    if more["days"] > 30 and share >= 50:
        return f"Next: {need}. Even with half of the users that takes over a month."
    if more["days"] > 30:
        return f"Next: {need}. At {share}% that takes over a month, so give it to more users."
    plural = "day" if more["days"] == 1 else "days"
    return f"Next: wait about {more['days']} more {plural}. {need}."
