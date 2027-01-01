"""Every figure on the page, counted from the rows and the sender's log of one run."""

from .db import district_tx
from .models import Application, Confirmation
from .names import BIG, NUMBERS, district
from .rush import FAIR_LIMIT_SECONDS, QUIET_LEAD_SECONDS

STEP = 0.25


def rows(run):
    """Each district reads its own rows: nothing here can see two at once."""
    applications, confirmations = [], []
    for number in NUMBERS:
        with district_tx(number):
            applications += Application.objects.filter(run_id=run).values(
                "id", "district_id", "client_key", "received_at", "started_at", "confirmed_at")
            confirmations += Confirmation.objects.filter(run_id=run).values_list("application_id", flat=True)
    return applications, confirmations


def seconds(value):
    return round(value, 1)


def build(run, setting, started, sends, log, events):
    applications, confirmations = rows(run)
    stored = {a["client_key"]: a for a in applications}
    confirmed = set(confirmations)
    sent = set(log["first_sent"])
    waits = {key: stored[key]["confirmed_at"].timestamp() - log["first_sent"][key]
             for key in sent if key in stored and stored[key]["confirmed_at"]}
    at = {send["key"]: send["at"] for send in sends if not send.get("again")}
    others = [key for key in waits if log["district_of"][key] != BIG]
    quiet = [waits[key] for key in others if at[key] < QUIET_LEAD_SECONDS - 0.5]
    rushing = [waits[key] for key in others if at[key] >= QUIET_LEAD_SECONDS]
    big_rush = [key for key in waits if log["district_of"][key] == BIG and at[key] >= QUIET_LEAD_SECONDS]
    big_total = (max(stored[key]["confirmed_at"].timestamp() for key in big_rush)
                 - min(log["first_sent"][key] for key in big_rush))

    end = max((a["confirmed_at"].timestamp() for a in applications if a["confirmed_at"]), default=started) - started
    times = [round(i * STEP, 2) for i in range(int(end / STEP) + 2)]
    spans = {number: [] for number in NUMBERS}
    for a in applications:
        if a["started_at"]:
            spans[a["district_id"]].append((a["received_at"].timestamp() - started,
                                            a["started_at"].timestamp() - started))
    series = {number: [sum(1 for s, e in spans[number] if s <= t < e) for t in times] for number in NUMBERS}
    scale = {event["what"]: round(event["at"] - started, 2) for event in events}
    oldest_age = 0.0
    if "asked" in scale:
        queued = [s for spanned in spans.values() for s, e in spanned if s <= scale["asked"] < e]
        oldest_age = scale["asked"] - min(queued, default=scale["asked"])

    longest = max(rushing)
    return {
        "setting": setting,
        "limit": FAIR_LIMIT_SECONDS,
        "others_longest_wait": seconds(longest),
        "quiet_longest_wait": seconds(max(quiet)),
        "big_total": seconds(big_total),
        "big_name": district(BIG),
        "answer": answer(longest, max(quiet)),
        "rush": {"big": sum(1 for s in sends if s["district"] == BIG and not s.get("again")),
                 "others": sum(1 for s in sends if s["district"] != BIG)},
        "counts": {
            "sent": len(sent), "stored": len(applications), "confirmed": len(confirmed),
            "lost": len(sent) - len([a for a in applications if a["id"] in confirmed]),
            "double": len(applications) - len(stored) + len(confirmations) - len(confirmed),
            "sent_twice": log["sent_twice"],
            "busy_replies": log["busy"][BIG],
            "busy_replies_other_districts": sum(v for k, v in log["busy"].items() if k != BIG),
        },
        "busy_sample": log["busy_sample"],
        "busiest_second": {
            "big": busiest(log, at, lambda d: d == BIG),
            "other": max(busiest(log, at, lambda d, n=n: d == n) for n in NUMBERS if n != BIG),
        },
        "series": {"t": times, "big": series[BIG],
                   "others": [series[n] for n in NUMBERS if n != BIG]},
        "third_worker": {"asked_at": scale.get("asked", 0), "working_at": scale.get("working", 0),
                         "stopped_at": scale.get("stopped", 0), "oldest_wait_then": seconds(oldest_age)},
    }


def busiest(log, at, wanted):
    """The most applications one district first sent within any one second."""
    times = sorted(t for key, t in log["first_sent"].items() if wanted(log["district_of"][key]))
    best, start = 0, 0
    for end, t in enumerate(times):
        while t - times[start] > 1:
            start += 1
        best = max(best, end - start + 1)
    return best


def answer(longest, quiet):
    if longest <= FAIR_LIMIT_SECONDS:
        return (f"No. Families in the other 11 districts waited at most {seconds(longest)} seconds for their "
                f"confirmation; on a quiet day it is {seconds(quiet)} seconds.")
    return (f"Yes. Families in the other 11 districts waited up to {seconds(longest)} seconds for their "
            f"confirmation; on a quiet day it is {seconds(quiet)} seconds.")
