"""Turns the evidence into one answer per pilot, and says what would change it."""
import math
import random
from typing import Annotated

from pydantic import BaseModel, Field

from .evidence import quality, reads_per_arm, reviewers_needed, time_saved
from .log import Case

UNEVEN_READS = 0.10
LABEL = {"go": "Go live", "fix": "Fix first", "test": "Keep testing", "redo": "Run the test again", "stop": "Stop"}


class Pilot(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    owner: str = Field(default="", max_length=80)
    annual_cases: int = Field(default=10_000, ge=1, le=100_000_000)
    hourly_rate: float = Field(default=60, gt=0, le=2_000, allow_inf_nan=False)
    yearly_cost: float = Field(default=50_000, ge=0, le=1_000_000_000, allow_inf_nan=False)
    left_out: list[Annotated[str, Field(max_length=80)]] = Field(default=[], max_length=50)


class Settings(BaseModel):
    limit_points: float = Field(default=4, ge=0.5, le=20, allow_inf_nan=False)
    reads_per_week: int = Field(default=120, ge=1, le=10_000)


class CannotDecide(ValueError):
    pass


def names(items: list[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def points(share: float) -> str:
    return f"{share * 100:.1f}"


def _groups(cases: list[Case], margin: float) -> list[dict]:
    return [{"group": g} | quality([c for c in cases if c.group == g], margin) for g in sorted({c.group for c in cases})]


def _add_reads(groups: list[dict], overall: dict, margin: float) -> int:
    usual_rate = (overall["usual_wrong"] + 1) / (overall["usual_reads"] + 2)
    need = reads_per_arm(usual_rate, margin)
    for q in [*groups, overall]:
        short = max(0, need - q["ai_reads"]) + max(0, need - q["usual_reads"])
        q["more_reads"] = 0 if q["status"] != "unsure" else short or 2 * need
        q["close_call"] = q["status"] == "unsure" and not short
    return max(sum(g["more_reads"] for g in groups), overall["more_reads"])


def judge(rows: list[Case], pilot: Pilot, settings: Settings) -> tuple[dict, list[str]]:
    margin = settings.limit_points / 100
    everyone = _groups(rows, margin)
    known = {g["group"]: g["status"] for g in everyone}
    if unknown := [g for g in pilot.left_out if g not in known]:
        raise CannotDecide(f"{pilot.name}: the log has no member group {names(unknown)}.")
    left_out = [g for g in known if g in pilot.left_out and known[g] != "within"]
    notices = [f"{pilot.name}: {g} is back in. Its second reads are within your limit, so there is no safety reason to leave "
               "it out." for g in known if g in pilot.left_out and known[g] == "within"]
    kept = [c for c in rows if c.group not in left_out]
    if not kept:
        raise CannotDecide(f"{pilot.name}: at least one member group must stay in.")

    share = len(kept) / len(rows)
    volume = pilot.annual_cases * share
    break_even = pilot.yearly_cost / (volume * pilot.hourly_rate / 60)
    t = time_saved(kept)
    groups = [g for g in everyone if g["group"] not in left_out]
    overall = quality(kept, margin)
    more_reads = _add_reads(groups, overall, margin)
    worse = [g["group"] for g in groups if g["status"] == "worse"]
    unsure = [g for g in groups if g["status"] == "unsure"]

    if t["fair"] is None:
        pays = "no_comparison"
    elif t["lo"] > break_even:
        pays = "pays"
    elif t["hi"] < break_even:
        pays = "does_not_pay"
    else:
        pays = "unsure"

    more_reviewers, why, action = None, [], ""
    if pays == "does_not_pay":
        if t["fair"] < 0:
            why.append(f"Counted fairly, a case takes {-t['fair']:.1f} minutes longer with AI.")
        else:
            why.append(f"It saves {t['fair']:.1f} minutes a case and at most {t['hi']:.1f}. "
                       f"It needs {break_even:.1f} to pay for itself.")
    elif pays == "pays":
        why.append(f"It saves at least {t['lo']:.1f} minutes a case. It needs {break_even:.1f} to pay for itself.")
    elif pays == "unsure":
        why.append(f"The saving is somewhere between {t['lo']:.1f} and {t['hi']:.1f} minutes a case, and it needs "
                   f"{break_even:.1f} to pay for itself.")
        more_reviewers = reviewers_needed(t["fair"], break_even, t["sd"], len(t["by_reviewer"]))
    else:
        why.append(f"Only {len(t['by_reviewer'])} of {t['reviewers']} reviewers worked both ways on the same kind of case, "
                   "so the log cannot separate the tool from the people who used it.")
    for g in groups:
        if g["status"] == "worse":
            why.append(f"{g['group']}: {points(g['diff'])} more wrong results in every 100 cases with AI.")
    if overall["status"] == "worse" and not worse:
        why.append(f"Across all members there are {points(overall['diff'])} more wrong results in every 100 cases with AI.")
    for g in unsure if pays != "does_not_pay" else []:
        reads = g["ai_reads"] + g["usual_reads"]
        why.append(f"{g['group']}: still too close to call after {reads:,} second reads." if g["close_call"]
                   else f"{g['group']}: {reads:,} second reads are too few to rule out harm.")

    harmed = worse or (["all members"] if overall["status"] == "worse" else [])
    outside = f" {names(left_out)} {'stays' if len(left_out) == 1 else 'stay'} on the usual way of working." if left_out else ""
    if pays == "does_not_pay":
        verdict, action = "stop", "Switch it off and end the spend."
    elif harmed:
        verdict = "fix"
        action = f"Switch it off for {names(harmed)} today and send the wrong cases to whoever builds it."
        if worse and len(worse) < len(groups):
            action += f" The rest may go on without {'that group' if len(worse) == 1 else 'those groups'}. Open the pilot and press Leave out."
    elif pays == "no_comparison":
        verdict, action = "redo", "Have every reviewer work both ways. Make the assignment sheet below."
    elif pays == "unsure" or unsure or overall["status"] == "unsure":
        verdict, steps = "test", []
        if more_reviewers:
            steps.append(f"test with {more_reviewers} reviewers instead of {len(t['by_reviewer'])}")
        elif pays == "unsure":
            steps.append("ask for a lower running cost, because more testing is unlikely to show that it pays")
        if more_reads:
            steps.append(f"get {more_reads:,} more second reads")
        action = f"{' and '.join(steps)}."
        action = action[0].upper() + action[1:]
    else:
        verdict, action = "go", "Give it to every reviewer."
    action += outside

    warnings = []
    read = {a: [bool(c.read) for c in kept if c.arm == a] for a in ("ai", "usual")}
    if all(read.values()):
        ai, usual = (sum(v) / len(v) for v in (read["ai"], read["usual"]))
        if abs(ai - usual) > UNEVEN_READS:
            warnings.append(f"{ai:.0%} of AI cases were read twice against {usual:.0%} of the others. If someone picked which "
                            "cases to read, the error rates are not a fair comparison.")
    everything = time_saved(rows)["reported"]
    hours = None if t["fair"] is None else t["fair"] * volume / 60
    pays_at = t["lo"] * volume * pilot.hourly_rate / 60 if pays in ("unsure", "does_not_pay") and t["lo"] > 0 else None
    return {
        "name": pilot.name, "owner": pilot.owner, "verdict": verdict, "label": LABEL[verdict], "why": why, "action": action,
        "time": t, "pays": pays, "break_even": break_even, "overall": overall, "groups": groups,
        "left_out": left_out, "left_out_cases": round(pilot.annual_cases - volume), "annual_cases_kept": volume,
        "hourly_rate": pilot.hourly_rate, "yearly_cost": pilot.yearly_cost, "cases": len(rows),
        "reported_hours": None if everything is None else everything * pilot.annual_cases / 60, "hours_year": hours,
        "net_year": None if hours is None else hours * pilot.hourly_rate - pilot.yearly_cost,
        "more_reads": more_reads, "more_reviewers": more_reviewers,
        "pays_below_cost": pays_at, "warnings": warnings,
    }, notices


def reads_plan(results: list[dict], per_week: int) -> list[dict]:
    """Second readers are scarce, so they go first to pilots that reads alone can settle, by money settled per read."""
    waiting = [r for r in results if r["verdict"] == "test" and r["pays"] == "pays" and r["more_reads"]]
    plan, done = [], 0
    for r in sorted(waiting, key=lambda r: -r["net_year"] / r["more_reads"]):
        done += r["more_reads"]
        plan.append({"pilot": r["name"], "reads": r["more_reads"], "net_year": r["net_year"],
                     "per_read": r["net_year"] / r["more_reads"], "done_week": math.ceil(done / per_week),
                     "groups": [{"group": g["group"], "reads": g["more_reads"]} for g in r["groups"] if g["more_reads"]]})
    return plan


def note(results: list[dict], plan: list[dict], settings: Settings, head: dict) -> str:
    out = ["AI pilots: what the case logs support",
           f"The pilots reported {head['reported_hours']:,} hours a year. The logs back {head['backed_hours']:,}."]
    for key, title in LABEL.items():
        if chosen := [r for r in results if r["verdict"] == key]:
            out.append("\n".join([title.upper()] + [f"- {r['name']}: {' '.join(r['why'])} {r['action']}" for r in chosen]))
    if plan:
        out.append("\n".join([f"SECOND READS ({settings.reads_per_week} a week)"] + [
            f"- {p['pilot']}: {p['reads']:,} reads, done in week {p['done_week']}" for p in plan]))
    out.append(f"We accept at most {settings.limit_points:g} more wrong results in 100 cases, for every member group. Each range "
               "is set so that a wrong call happens at most about 1 time in 20.")
    return "\n\n".join(out)


def decide(cases: list[Case], pilots: list[Pilot], settings: Settings) -> dict:
    in_log = sorted({c.pilot for c in cases})
    given = [p.name for p in pilots]
    if sorted(given) != in_log:
        raise CannotDecide(f"The log holds {names(in_log)}, but the settings are for {names(given) if given else 'no pilot'}.")
    results, notices = [], []
    for p in pilots:
        result, said = judge([c for c in cases if c.pilot == p.name], p, settings)
        results.append(result)
        notices += said
    head = {
        "reported_hours": round(sum(r["reported_hours"] or 0 for r in results)),
        "backed_hours": round(sum(r["hours_year"] for r in results if r["verdict"] == "go")),
        "counts": {k: sum(r["verdict"] == k for r in results) for k in LABEL},
    }
    plan = reads_plan(results, settings.reads_per_week)
    return {"pilots": results, "notices": notices, "head": head, "reads": plan, "note": note(results, plan, settings, head)}


def fair_test(rows: list[Case], per_kind: int) -> list[dict]:
    """For each reviewer and kind of case, the order in which the next cases are worked: 2 with AI in every 4."""
    rng = random.Random(f"{rows[0].pilot}/{per_kind}")
    sheet = []
    for reviewer in sorted({c.reviewer for c in rows}):
        for kind in sorted({c.kind for c in rows}):
            order: list[str] = []
            while len(order) < per_kind:
                block = ["ai", "ai", "usual", "usual"]
                rng.shuffle(block)
                order += block
            sheet.append({"reviewer": reviewer, "case_type": kind, "order": order})
    return sheet
