"""Turns the record of last season and a run into the words and figures on the page."""

import csv
import io
import json
from functools import lru_cache
from pathlib import Path

from . import estimate, verdict
from .model import AI_STEPS, ASSUMPTIONS, ROLE_NAMES, STEP_NAMES, STEPS, STYLES

DATA = Path(__file__).parent / "data"
DAY = "March 9"
TRIAL = 8

WAITING_FOR = {
    "mood": "still waiting for a mood and idea",
    "concept": "still waiting for concept drawings",
    "review": "still waiting for the design review",
    "tech": "still waiting for a tech pack",
    "sample": "still at the factory for a sample",
    "fit": "still waiting for the fit and line review",
    "pictures": "still waiting for selling pictures",
    "linesheet": "still waiting for the line sheet",
}
MEANING = {
    "tech": "the sheet with measurements and materials that the factory sews from",
    "fit": "the sample is tried on, and the people who sell the collection decide what stays",
    "linesheet": "the sales page with pictures, sizes and prices for store buyers",
}
STAYS_HUMAN = {
    "concept": "The designer picks and reworks the drawings. The head of design decides at the design review.",
    "tech": "A technical designer signs the tech pack. Fit on a body is judged at the fitting.",
    "pictures": "The head of design approves each picture. No picture of a person without consent and notice.",
    "linesheet": "Sales decides what is offered. Prices and sizes come from the product record, never from AI.",
}
INTO = {
    "concept": ("the mood board, last season's best shapes, fabric and price limits",
                "drawings that the designer reworks; the reworked file is what moves on"),
    "tech": ("the approved drawing, the last approved fit of a similar style, the fabric list",
             "a filled tech pack: measurements, materials, stitching notes"),
    "pictures": ("photos of the approved sample, the brand's picture rules",
                 "selling pictures of the garment, without people as the first step"),
    "linesheet": ("the approved pictures, the product record with prices and sizes",
                  "a sales page per style; code copies prices and sizes from the record"),
}
REFUSES = {
    "concept": "a drawing with another brand's mark, or one sent on with no reworking by the designer",
    "tech": "a measurement that differs from the similar approved style without a written reason",
    "pictures": "a garment that differs from the sample; a person made by AI without written consent and a notice",
    "linesheet": "any price or size that differs from the product record",
}
RIGHTS = {
    "concept": ("The U.S. Copyright Office concludes that prompts alone do not give enough control over the "
                "result, while a person's own creative selection, arrangement or changes can be protected. So "
                "the designer's reworking is a step of the new path and is kept on file.",
                [("U.S. Copyright Office, Copyright and Artificial Intelligence, Part 2",
                  "https://www.copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-2-Copyrightability-Report.pdf")]),
    "pictures": ("A New York law text asks for a clear notice in an advertisement that shows a person made by "
                 "AI, and the state's labor department says a model's written consent is needed for a digital "
                 "replica, naming scope, purpose, pay and length of time. So the checker refuses a picture "
                 "without the consent or the notice. Simplest first step: garments without people.",
                 [("New York bill S8420A, text", "https://legislation.nysenate.gov/pdf/bills/2025/S8420A"),
                  ("New York Department of Labor, fashion management and clients",
                   "https://dol.ny.gov/responsibilities-fashion-management-and-clients")]),
    "tech": ("A person who signs for the tech pack compares every measurement with the last approved fit of a "
             "similar style.", []),
    "linesheet": ("Prices and sizes come from the brand's own product record by code, never from the AI's text.", []),
}


def rows():
    with (DATA / "last_season.csv").open() as f:
        return list(csv.DictReader(f))


@lru_cache(maxsize=1)
def brand():
    return estimate.params_from_record(rows())


@lru_cache(maxsize=1)
def compared():
    """All four steps, run once when first asked. The record does not change, so neither does this."""
    return verdict.run(brand())


def number(x):
    return int(round(x))


def people_at(step):
    """role -> how many different people did this step last season."""
    found = {}
    for r in rows():
        if r["step"] == step and r["who"] != "Factory":
            found.setdefault(r["who"].rsplit(" ", 1)[0], set()).add(r["who"])
    return {role: len(v) for role, v in found.items()}


def many(count, role):
    name = role.lower()
    if count == 1:
        return f"1 {name}"
    return f"{count} {'heads of ' + name[8:] if name.startswith('head of ') else name + 's'}"


def joined(words):
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def training(step):
    roles = people_at(step)
    checker = ROLE_NAMES[ASSUMPTIONS[step].checker]
    if checker not in roles:
        roles[checker] = brand().people[ASSUMPTIONS[step].checker][0]
    if step == "concept":
        roles["Head of design"] = 1
    return [many(n, role) for role, n in roles.items()]


def path(result):
    return [{"key": s, "name": STEP_NAMES[s], "meaning": MEANING.get(s, ""),
             "hours": number(result["hours"][s]), "waiting": round(result["waits"][s], 1)} for s in STEPS]


def longest(result):
    """The longest wait for one of the brand's own people. The factory's weeks are not one of them."""
    step = max((s for s in STEPS if s != "sample"), key=lambda s: result["waits"][s])
    return {"key": step, "name": STEP_NAMES[step], "days": round(result["waits"][step], 1)}


def start():
    """The path as it was last season, before anything is run."""
    p = brand()
    waits = estimate.recorded_waits(estimate.read(rows()))
    hours = {}
    for r in rows():
        if r["hours"]:
            hours[r["step"]] = hours.get(r["step"], 0.0) + float(r["hours"])
    return {
        "path": path({"hours": {s: hours.get(s, 0.0) for s in STEPS}, "waits": waits}),
        "people": {ROLE_NAMES[role]: n for role, (n, _) in p.people.items()},
        "deadline": p.deadline,
        "plays": verdict.PLAYS,
    }


def _styles(n):
    return f"{n} style" if n == 1 else f"{n} styles"


def headline(step, hours, before, after, stuck):
    change = number(after) - number(before)
    if change == 0:
        ready = f"not one more style ready on {DAY}"
    elif change > 0:
        ready = f"{_styles(change)} more ready on {DAY}"
    else:
        ready = f"{_styles(-change)} fewer ready on {DAY}"
    moved = f"{number(hours)} hours back" if hours >= 0 else f"{number(-hours)} hours more work"
    text = f"{STEP_NAMES[step]}: {moved}, and {ready}."
    left = STYLES - number(after)
    if left > 0:
        most = max(stuck, key=stuck.get)
        text += f" Of the {left} not ready, the largest group is {WAITING_FOR[most]} that day."
    return text


def answer_line(step, result):
    answer, choices = result["answer"], result["choices"]
    if answer["kind"] == "close":
        a, b = (STEP_NAMES[s].lower() for s in answer["steps"])
        return f"Too close to call: try both on {TRIAL} styles. The two are {a} and {b}."
    if answer["kind"] == "none":
        why = {"factory": "the factory's weeks for the samples set the pace.",
               "spread": "no single step of the four holds up enough styles."}[answer["reason"]]
        return f"No step brings more styles by {DAY}: {why}"
    best, share = answer["step"], answer["lowest_share"]
    stays = f"as long as AI does at least {share} percent of the drafting."
    if share == round(100 * ASSUMPTIONS[best].share):
        stays = stays[:-1] + ", which is just what is assumed here."
    if best == step:
        return f"This stays the best first step {stays}"
    return (f"{STEP_NAMES[best]} would bring more: {number(choices[best]['ready'])} styles ready. "
            f"It stays the best first step {stays}")


def run(step):
    """Really runs the collection before and after, with the same chance in both."""
    p = brand()
    before = verdict.play(p)
    after = verdict.play(verdict.with_ai(p, step))
    back = sum(before["hours"].values()) - sum(after["hours"].values())
    everything = compared()
    a = ASSUMPTIONS[step]
    repair = None
    if "repair_ready" in everything["choices"][step] and number(after["ready"]) < number(before["ready"]):
        repair = ("More drawings mean more for the head of design to look at. If no more drawings per style are "
                  f"brought to the design review than today, {number(everything['choices'][step]['repair_ready'])} "
                  "styles are ready.")
    extra = None
    if a.review_factor != 1.0:
        extra = (f"The head of design's wait at the design review goes from {before['waits']['review']:.1f} to "
                 f"{after['waits']['review']:.1f} days per style.")
    return {
        "step": step, "name": STEP_NAMES[step], "plays": verdict.PLAYS,
        "headline": headline(step, back, before["ready"], after["ready"], after["stuck"]),
        "ready": {"before": number(before["ready"]), "after": number(after["ready"])},
        "hours_back": number(back),
        "longest": {"before": longest(before), "after": longest(after)},
        "path": path(after), "before_path": path(before),
        "answer": answer_line(step, everything), "repair": repair, "extra": extra,
        "factory_days": round(after["waits"]["sample"], 1),
        "people": {"checker": ROLE_NAMES[a.checker], "checks": a.checks, "check_hours": a.check_hours,
                   "training": training(step), "stays": STAYS_HUMAN[step]},
    }


def first_sentence(step, name, answer):
    """The sheet must not recommend a step that the run does not."""
    trial = f"a trial on {TRIAL} styles, with a named person checking every draft"
    if answer["kind"] == "step" and answer["step"] == step:
        return f"Let AI draft the {name.lower()} in {trial}."
    if answer["kind"] == "step":
        other = STEP_NAMES[answer["step"]].lower()
        return (f"Do not start here: the {other} brings more styles. This sheet shows what {trial} of the "
                f"{name.lower()} would take.")
    if answer["kind"] == "close" and step in answer["steps"]:
        return f"Let AI draft the {name.lower()} in {trial}, next to the other step that is as close."
    if answer["kind"] == "close":
        return (f"Do not start here: two other steps bring more. This sheet shows what {trial} of the "
                f"{name.lower()} would take.")
    return f"No step brings more styles by {DAY}. A trial of the {name.lower()} would be for the hours only."


def playbook(step):
    r = run(step)
    a = ASSUMPTIONS[step]
    p = brand()
    drafter = max(p.work[step], key=p.work[step].get)
    today = p.work[step][drafter]
    then = today * (1 - a.share) + a.check_hours
    change = r["ready"]["after"] - r["ready"]["before"]
    ready = (f"stays at {r['ready']['after']}" if change == 0
             else f"goes from {r['ready']['before']} to {r['ready']['after']}")
    back_share = round(100 * p.back["fit" if step in ("tech", "pictures", "linesheet") else "review"])
    gate = "fit and line review" if step in ("tech", "pictures", "linesheet") else "design review"
    people = joined(training(step))
    return {
        "name": r["name"],
        "decision": [
            first_sentence(step, r["name"], compared()["answer"]),
            f"On the assumptions stated here, the number of styles ready on {DAY} {ready} of {STYLES}, "
            f"and the season's work changes by {abs(r['hours_back'])} hours "
            f"{'less' if r['hours_back'] >= 0 else 'more'}.",
            r["answer"],
        ],
        "before": f"{ROLE_NAMES[drafter]} drafts: about {today:.1f} hours a style.",
        "after": (f"AI drafts, {ROLE_NAMES[drafter].lower()} finishes, {ROLE_NAMES[a.checker].lower()} checks "
                  f"{a.checks}: about {then:.1f} hours a style."),
        "into": INTO[step][0], "out": INTO[step][1], "refuses": REFUSES[step],
        "weeks": [
            f"Week 1: train {people} on the draft, the check and what gets refused.",
            f"Week 2 and on: run {TRIAL} styles. Note the hours of drafting and of checking for each.",
            f"After the {TRIAL} styles: compare with this page and decide: widen, change or stop.",
        ],
        "watch": f"Hours of work per style at this step, checking included. Today {today:.1f}, expected {then:.1f}.",
        "stop": (f"Stop if those hours are not below {today:.1f} over the {TRIAL} styles, or if more than "
                 f"{back_share} percent are sent back at the {gate}, which was last season's share."),
        "rights": RIGHTS[step][0], "sources": RIGHTS[step][1],
    }


def assumptions():
    return [{"step": STEP_NAMES[s], "share": round(100 * a.share), "checker": ROLE_NAMES[a.checker],
             "check_hours": a.check_hours,
             "extra": ("Head of design has 80 percent more to look at in the design review" if a.review_factor != 1
                       else f"Head of design takes {a.approve_extra} hours more to approve" if a.approve_extra
                       else "none")} for s, a in ((s, ASSUMPTIONS[s]) for s in AI_STEPS)]


def forty():
    data = json.loads((DATA / "forty.json").read_text())
    brands = data["brands"]
    total = {k: sum(b[k] for b in brands) for k in ("ours_right", "rule_right", "ours_fewer", "rule_fewer")}
    wrong = [b for b in brands if not b["ours_right"]]
    # the case to open: where the rule was right and this page was not, if there is one
    case = next((b for b in wrong if b["rule_right"]), wrong[0] if wrong else None)
    opened = None
    if case:
        t = case["truth"]
        opened = {
            "number": brands.index(case) + 1,
            "truth": said(t["answer"]), "ours": said(case["ours"]), "rule": STEP_NAMES[case["rule"]],
            "rows": [{"step": STEP_NAMES[s], "truth": round(t["ready"][s], 1),
                      "ours": round(case["ours_ready"][s], 1)} for s in AI_STEPS],
            "truth_base": round(t["base"], 1), "ours_base": round(case["ours_base"], 1),
        }
    easy = [b for b in brands if b["type"] == "most_hours_is_best"]
    return {"brands": len(brands), "wrong": len(wrong),
            "easy": {"brands": len(easy), "ours": sum(b["ours_right"] for b in easy),
                     "rule": sum(b["rule_right"] for b in easy)},
            "nothing_helps": sum(b["truth"]["answer"]["kind"] == "none" for b in brands),
            "case": opened, **total}


def said(answer):
    if answer["kind"] == "none":
        return "No step brings more styles"
    if answer["kind"] == "close":
        return "Too close to call: " + " or ".join(STEP_NAMES[s].lower() for s in answer["steps"])
    return STEP_NAMES[answer["step"]]


def csv_text():
    out = io.StringIO()
    out.write((DATA / "last_season.csv").read_text())
    return out.getvalue()
