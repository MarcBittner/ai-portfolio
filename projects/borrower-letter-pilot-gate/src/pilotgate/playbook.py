"""The hand-over sheet: what was tested, what was decided, how to run it, and the prompt itself."""
from .reader import NAMES, ROUTES, prompt

TITLES = {"not_yet": "Not yet", "shadow": "Shadow run", "release": "Release with spot checks", "not_worth": "Do not build",
          "cannot": "Cannot be judged"}
MODES = {"shadow": "Shadow run", "sampling": "Spot checks", "hands_off": "Hands off"}
STEPS = {
    "not_yet": ["Keep sorting by hand.", "Fix the sheet on practice letters, then test it on letters nobody has opened."],
    "cannot": ["Keep sorting by hand.", "Collect labelled letters of each type and hold half of them back."],
    "not_worth": ["Keep sorting by hand.", "Look for a step where people spend more minutes per letter."],
    "shadow": ["The AI sorts. A person still reads every letter, as today.",
               "Log each letter with a clock that it filed as ordinary mail. One is enough to stop and fix the sheet.",
               "Take the log back to this gate when the count above is reached."],
    "release": ["Clock letters go straight to the desk that owns them, and the desk confirms the type.",
                "Letters the AI is unsure of go to a person.",
                "A person reads the spot-check share of ordinary mail. A missed clock there stops the pilot."],
}


def _cell(s: str) -> str:
    return " ".join(str(s).split()).replace("|", "\\|")


def build(sheet: dict, letters: list[dict], answers: list[dict], result: dict, v: dict, by: str,
          reader: str = "rules") -> str:
    g, h, p = result["gate"], result["held"], result["practice"]
    out = [f"# Borrower letter sorting: {TITLES[g['status']]}", "", g["why"], "", "## What was tested", "",
           f"Read by: {_cell(by)}", "",
           *(["**No AI model read these letters.** The result holds for the phrase rules only. Have your model read the letters with "
              "the prompt below, and judge again, before you start a run with it.", ""] if reader == "rules" else []),
           "| Letters | Read | With a clock | Missed clock | Wrong desk | False alarm | To a person |",
           "|---|---|---|---|---|---|---|"]
    for name, t in (("Practice (used to write the sheet)", p), ("Held back (not opened)", h)):
        out.append(f"| {name} | {t['n']} | {t['clock']} | {t['missed']} | {t['wrong_desk']} | {t['false_alarm']} | {t['person']} |")
    if h["clock"]:
        out += ["", f"The true miss rate could be as high as {result['upper'] * 100:.1f}% (exact 95% upper limit). "
                    f"The limit you set is {v['tolerance_pct']:g}%."]
    if result["need_more"]:
        out.append(f"Unseen clock letters still needed without another miss: {result['need_more']}"
                   + (f", about {result['need_days']} working days of mail." if result["need_days"] is not None else "."))
    out += ["", "## How to run it", ""] + [f"{n}. {s}" for n, s in enumerate(STEPS[g["status"]], 1)]
    if result["modes"]:
        out += ["", "## What a month looks like", "",
                f"Today: {result['today']['hours']:,} hours, ${result['today']['cost']:,.0f}.", "",
                "| Way of running | Hours | Cost | Missed clocks, as measured | Missed clocks, worst case | Better than today by |",
                "|---|---|---|---|---|---|"]
        for m in result["modes"]:
            out.append(f"| {MODES[m['mode']]} | {m['hours']:,} | ${m['cost']:,.0f} | {m['missed']:,.0f} | {m['missed_worst']:,.0f} "
                       f"| {'-' if m['net'] < 0 else ''}${abs(m['net']):,.0f} |")
        out += ["", f"Inputs: {v['volume']:,} letters a month, {v['read_min']:g} minutes to sort one by hand, "
                    f"{v['confirm_min']:g} to confirm, {v['reroute_min']:g} to re-route, ${v['rate']:g} an hour, "
                    f"${v['miss_cost']:,g} for a missed clock, ${v['running']:,g} a month to run."]
    by_id = {a["id"]: a for a in answers}
    wrong = [x for x in letters if x["set"] == "practice" and x["id"] in by_id
             and by_id[x["id"]]["route"] not in (x["truth"], "person")]
    out += ["", "## Practice letters it still gets wrong", ""]
    out += [f"- {_cell(x['id'])}: is {NAMES[x['truth']]}, filed as {NAMES[by_id[x['id']]['route']]}" for x in wrong] or ["None."]
    out += ["", "## Before it goes live", "", "- Compliance confirms the four definitions and the deadlines.",
            "- The person who owns the mailbox signs for the way of running.",
            "- Any change to the sheet needs a new test on letters nobody has opened.", "", "## The sheet", ""]
    out += [f"- {NAMES[r]}: {_cell(sheet['definitions'].get(r, ''))} Wording: {_cell('; '.join(sheet['cues'].get(r, [])) or 'none')}"
            for r in ROUTES]
    fence = "````"
    out += ["", "## The prompt", "", fence + "text", prompt(sheet).replace("````", "'''"), fence, ""]
    return "\n".join(out)
