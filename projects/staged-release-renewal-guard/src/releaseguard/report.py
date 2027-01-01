"""One answer for one choice: what the page shows and what the command prints."""

import sqlite3

from . import figures, words
from .rules import GUARDS, decide

# Each planned piece of work, and the figure it was meant to move.
WORK = {
    "android": [("Shorter bedtime check-in", "renewals"), ("New paywall screen", "trials"),
                ("Audio player crash fix", "crash_free"), ("Clearer cancel page", "cancellations"),
                ("Plan picker with yearly price", "first_payments")],
    "ios": [("Streak reminders", "renewals"), ("Faster first screen", "trials"),
            ("Lock screen timer rewrite", "crash_free"), ("Pause instead of cancel", "cancellations"),
            ("Plan picker with yearly price", "first_payments")],
    "web": [("Habit history page", "renewals"), ("Sign up in one step", "trials"),
            ("New checkout form", "first_payments"), ("Account page cleanup", "cancellations"),
            ("Player library update", "crash_free")],
}
SHOWN = (*GUARDS, "trials")


def report(conn: sqlite3.Connection, release: str, day: int, share: int, margin: int) -> dict:
    series = figures.stored(conn, release, share, day)
    if len(series) != day:
        raise LookupError(f"no figures for {release} at {share}% up to day {day}")
    d = decide(series, share, margin)
    metrics = {name: {**m, "label": words.LABEL[name], "words": words.sureness(name, m)}
               for name, m in d["metrics"].items()}
    first = metrics["first_payments"]
    if not first["new"] and not first["old"]:
        first["words"] = "no trial has ended yet"
    work = [{"piece": piece, "figure": words.LABEL[name], "new": metrics[name]["new"],
             "old": metrics[name]["old"], "words": metrics[name]["words"]} for piece, name in WORK[release]]
    return {
        "release": release, "day": day, "share": share, "margin": margin,
        "verdict": d["verdict"], "blocker": d["blocker"], "decided_on": d["decided_on"],
        "headline": words.headline(release, d), "reason": words.reason(d, margin),
        "next_step": words.next_step(release, d, share), "split": d["split"], "more": d["more"],
        "metrics": {name: metrics[name] for name in SHOWN}, "work": work,
        "events": figures.resends(conn, release, share, day),
    }
