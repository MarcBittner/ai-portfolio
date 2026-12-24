"""Turns a decision into the sentences on the screen."""

LABEL = {
    "rate": "Hold: get human ratings", "keep": "Keep v3 here", "more": "Hold: score more people twice",
    "as_is": "Release as it is", "bridge": "Release with a bridge", "rescore": "Score the history again",
}


def signed(x: float) -> str:
    return f"{x:+.1f}".replace("-", "−")


def span(i: dict) -> str:
    return f"{signed(i['low'])} to {signed(i['high'])}"


def explain(c: dict, tolerance: float, start: int) -> dict:
    verdict, shift, people, bridge, job = c["verdict"], c["shift"], c["people"], c["bridge"], c["job"]
    t = f"{tolerance:g}"
    checks = []

    def add(name, state, text):
        checks.append({"name": name, "state": state, "text": text})

    if people:
        add("Agrees with human raters", "bad" if verdict == "keep" else "ok",
            f"Of the session pairs that raters set apart, v3 orders {people['old']}% as they do, v4 {people['new']}% "
            f"({people['n']} people rated).")
    else:
        add("Agrees with human raters", "bad", "Fewer than 8 people have a human rating and a score from both judges.")
    if verdict not in ("rate", "keep"):
        same = verdict == "as_is"
        add("Same scale as v3", "ok" if same else "no", f"Same session, both judges: v4 gives {signed(shift['mean'])} points "
            f"({span(shift)}, {shift['n']} people)" + (f", inside ±{t}." if same else "."))
        if not same:
            at = f"{bridge['worst']}: {signed(bridge['miss'])}"
            text = {"bridge": f"A straight line from v4 back to v3 holds for people it was not fitted on. Largest miss, {at}, "
                              f"is inside ±{t}.",
                    "more": f"Too few people to tell whether a line back to v3 stays inside ±{t}.",
                    "rescore": f"A straight line back to v3 misses by too much. Largest miss, {at}. The limit is ±{t}."}
            add("Can be put back on v3’s scale", {"bridge": "ok", "more": "wait"}.get(verdict, "bad"), text[verdict])
        if verdict == "rescore":
            gone = [k for k, m in c["methods"].items() if m == "new_series"]
            kept = [k for k, m in c["methods"].items() if m == "rescore"]
            text = f"Kept for {' and '.join(kept)}: {'score those weeks with v4' if job['todo'] else 'v4 has scored those weeks'}. " if kept else ""
            text += f"Deleted for {' and '.join(gone)}: a new series starts in week {start}." if gone else ""
            add("Old transcripts still there", "wait" if gone else "ok", text.strip())
    say = {
        "rate": "Nobody can say yet whether v4 is as good a judge as v3 here.",
        "keep": f"v4 is the worse judge here. Score the weeks from {start} on with v3 until v4 is fixed.",
        "more": "The answer depends on who happened to be scored twice.",
        "as_is": "v4 reads this the way v3 did. The small shift that may be left is added to the margin.",
        "bridge": "The raters show no clear loss with v4, but it uses another scale. Put its scores back on v3’s scale and the line goes on.",
        "rescore": "The raters show no clear loss with v4, but its scale bends. Only one judge for all weeks gives a fair line. "
                   "Coaching advice stays held until its cut-off is set again on v4’s scale.",
    }[verdict]
    if verdict == "more":
        say += (f" {c['need']} people are needed." if job["todo"] else
                f" {c['need']} people are needed and nobody is left to add. Wait a week, or accept a wider limit.")
    return {"label": LABEL[verdict], "say": say, "checks": checks}
