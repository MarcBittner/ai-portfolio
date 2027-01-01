"""After the release: the days go by, and a step that starts to go wrong is taken back.

Each reply moves the odds between "as good as its limit" and "four times worse". At 20 to 1 the step stops sending alone.
If the step stays as good as its limit, the chance of a false stop is at most 1 in 20 over the whole run,
however often we look (Ville's inequality), which a daily repeated 95 % test would not give."""
from itertools import groupby
from math import exp, log

from .model import Answer, Map, Settings
from .replay import router, run
from .tickets import Dataset, Ticket

STOP_AT = log(20)


def weight(limit: float) -> tuple[float, float]:
    bad = min(4 * limit, 0.9)
    return log(bad / limit), log((1 - bad) / (1 - limit))


def run_live(d: Dataset, live: list[Ticket], m: Map, answers: list[Answer], s: Settings) -> dict:
    cleared = {p["id"]: p for p in run(d, m, answers, s)["paths"] if p["mode"] == "alone"}
    send_to = router(m)
    state = {k: {"odds": 0.0, "sent": 0, "wrong": 0, "stopped": False} for k in cleared}
    days, stops = [], []
    totals = {"tickets": len(live), "sent_alone": 0, "wrong_sent": 0, "wrong_without_stop": 0}
    for n, (_, group) in enumerate(groupby(live, key=lambda t: t.day), 1):
        row = {k: {"right": 0, "wrong": 0, "held": 0} for k in cleared}
        others = 0
        for t in group:
            step = send_to(t)
            if step is None or step.id not in cleared:
                others += 1
                continue
            bad, st, cell = t.did != step.answer, state[step.id], row[step.id]
            totals["wrong_without_stop"] += bad
            if st["stopped"]:
                cell["held"] += 1
                continue
            cell["wrong" if bad else "right"] += 1
            st["sent"] += 1
            st["wrong"] += bad
            totals["sent_alone"] += 1
            totals["wrong_sent"] += bad
            wrong_w, right_w = weight(cleared[step.id]["limit"])
            st["odds"] += wrong_w if bad else right_w
        # Outcomes come in overnight, so the decision falls at the end of the day.
        for k, st in state.items():
            row[k]["odds"] = exp(st["odds"])
            if not st["stopped"] and st["odds"] >= STOP_AT:
                st["stopped"] = True
                stops.append({"step": k, "answer": cleared[k]["answer"], "day": n, "sent": st["sent"],
                              "wrong": st["wrong"], "odds": exp(st["odds"])})
        days.append({"day": n, "steps": row, "others": others})
    return {"cleared": [{k: p[k] for k in ("id", "when", "answer", "limit")} for p in cleared.values()],
            "days": days, "stops": stops, "totals": totals}
