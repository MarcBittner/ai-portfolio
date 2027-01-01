"""Turns one run of the recorded day into the words and moments the page shows."""
from . import dc09
from .clock import at, span, words
from .data import REPORT, STORY, recorded_day
from .door import COPY_BEFORE_MOVE, play
from .report import compare, way_back
from .turns import moments, worst

STORY_NAME = "Walter B."
AXIS = (at(2027, 1, 2, 6), at(2027, 1, 4))


def place(t: int) -> float:
    return round(100 * (t - AXIS[0]) / (AXIS[1] - AXIS[0]), 2)


def count(n: int) -> str:
    return "One alarm" if n == 1 else f"{n} alarms"


def answer(c: dict) -> dict:
    if c["lost"]:
        head = f"No. {count(len(c['lost']))} would have been lost."
    elif c["late"]:
        head = f"No. {count(len(c['late']))} would have been late."
    else:
        head = "Yes. Group 3 may move."
    may = not (c["lost"] or c["late"])
    then = ("The way back stays open: the old system keeps receiving every signal." if may
            else "Group 3 stays on the old system. Nothing has to be undone.")
    return {"may_move": may, "head": head, "then": then}


def story(result) -> dict:
    day = recorded_day()
    last = next(b["last_report"] for b in day["buttons"] if b["account"] == STORY)
    old = next(a for a in result.old.alarms if a.account == STORY)
    new = next((a for a in result.new.alarms if a.account == STORY), None)
    if new is None:
        second, short = "The new one never rang: nobody told it that a report was due.", "never rang"
    elif new.opened - old.opened > 60:
        late = span(new.opened - old.opened)
        second = f"The new one rang {words(new.opened)}, {late} late: it only started counting at the move."
        short = f"rang {words(new.opened)}, {late} late"
    else:
        second = f"The new one rang {words(new.opened)} too, on time: it knew when his last report came."
        short = f"rang {words(new.opened)}, on time"
    return {
        "name": f"{STORY_NAME}, 81",
        "text": f"His button reports once a day. Last report {words(last)}, then nothing. "
                f"The old system rang {words(old.opened)}. {second}",
        "old": {"rang": place(old.opened), "short": f"rang {words(old.opened)}"},
        "new": {"rang": place(new.opened) if new else None, "short": short},
        "last": place(last), "move": place(day["start"]),
    }


def run(choice: int, saved: dict) -> dict:
    day = recorded_day()
    result = play(day, {"mode": choice})
    c = compare(result)
    others = [(o, n) for o, n in c["both"] if o.account != STORY]
    apart = max((abs(n.opened - o.opened) for o, n in others), default=0)
    wrong = [o for o in c["lost"] if o.account != STORY] + [o for o, _ in c["late"] if o.account != STORY]
    line = f"All {len(others)} other alarms rang in both, none more than {span(apart)} apart."
    if wrong:
        line = f"{len(others)} other alarms rang in both. {len(wrong)} more did not."
    twice = result.calls()
    if twice:
        line += (f" {'One person' if len(twice) == 1 else f'{len(twice)} people'} pressed twice within a minute:"
                 " one call, two presses.")
    rows = saved["turns"][str(choice)]
    damaged = f" {result.refused} damaged message got no answer, so the device sent it again." if result.refused == 1 else ""
    frame = dc09.frame(next(e for e in day["events"] if e["code"] == REPORT and not e["damaged"]))
    return {
        "choice": choice, "answer": answer(c), "story": story(result), "others": line + damaged,
        "calls_for_nothing": saved["calls_for_nothing"],
        "replayed": play(day, {"mode": 3}).replayed, "copied_at": words(day["start"] - COPY_BEFORE_MOVE),
        "way_back": {
            "moments": len(rows), "left_alone": sum(r["left_alone"] for r in rows),
            "twice": sum(bool(r["twice"]) for r in rows), "late": sum(bool(r["late"]) for r in rows),
            "worst": worst(rows),
        },
        "figures": saved["figures"],
        "message": frame.decode().replace("\n", "<LF>").replace("\r", "<CR>"),
    }


def who(account: str) -> str:
    return STORY_NAME if account == STORY else f"button {account}"


def turned(choice: int, k: int) -> dict:
    day = recorded_day()
    moment = moments()[k]
    result = play(day, {"mode": choice}, turn=moment)
    back = way_back(result)
    notes = []
    for o, _ in back["twice"]:
        desks = [f"by the {r.desk} desk {words(r.at)}" for r in result.rings if r.alarm.account == o.account]
        notes.append(f"{who(o.account)} was rung twice: {' and '.join(desks)}.")
    notes += [f"{who(o.account)} was rung {span(times[0] - o.opened)} late, {words(times[0])}."
              for o, times in back["late"]]
    notes += [f"Nobody rang {who(o.account)}." for o in back["left"]]
    after = sum(1 for r in result.rings if r.desk == "old" and r.at >= moment)
    return {
        "at": words(moment), "left_alone": len(back["left"]), "twice": len(back["twice"]),
        "late": len(back["late"]), "rung_by_old_after": after, "notes": notes,
    }
