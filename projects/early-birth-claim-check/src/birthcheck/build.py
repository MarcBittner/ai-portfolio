"""Works out everything the page shows, for the three definitions. Run when the image is built."""

import json
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from birthcheck import check, compare, generator, report, tables, years

PATH = Path(__file__).parent / "results.json"
AS_OF = date(2027, 1, 1)
NEXT_LOOK = AS_OF + timedelta(days=7)
DEFAULT = "first_talk"
SETTLE_GAIN = 2.0  # the difference per 100 births that "how many births would settle it" is worked out for
WHEN = {"signup": "she signs up", "first_talk": "her first talk", "third_talk": "her third talk"}


def _day(d: date) -> str:
    return f"{d:%A}, {d:%B} {d.day}"


def _sentence(plan: str, verdict: str, r: dict, pairs: int, needed: int) -> str:
    if verdict == "send":
        return (f"Among {pairs:,} members, {-r['diff']:.1f} fewer births in 100 came early than among similar "
                f"mothers, likely {report.span(r['low'], r['high'])}.")
    if verdict == "early":
        return (f"Among {pairs:,} members we cannot yet tell whether fewer births came early: likely "
                f"{report.span(r['low'], r['high'])} in 100. About {needed:,} member births would settle a "
                f"difference of {SETTLE_GAIN:.0f} in 100.")
    taken_back = f"We are withdrawing our last figure for plan {plan}"
    if r["worst"][1] > report.LIMIT:
        return f"{taken_back}: the members and the mothers set beside them are still too different to compare."
    return (f"{taken_back}: compared week by week, the difference in early births among members is "
            f"{report.span(r['low'], r['high'])} per 100 births.")


def _held(verdict: str, claim: dict, r: dict) -> dict | None:
    if verdict != "hold":
        return None
    name, gap = r["worst"]
    if gap > report.LIMIT:
        why = f"The two groups still differ in {compare.NAMES[name]}, by more than the limit of {report.LIMIT}."
    else:
        why = ("It set members beside mothers who never joined, whatever the week. A mother who gave birth early, "
               "before anyone could sign her up, counted against not joining.")
        if r["low"] < 0:
            why += f" A gain of up to {-r['low']:.1f} in 100 is still possible, but not the one we reported."
    return {
        "said": f"{report.figure(claim['diff'])} early births in 100 among members",
        "why": why,
        "next": f"The outcomes research lead looks at it next, by {_day(NEXT_LOOK)}.",
    }


def _plan(name: str, frame: pd.DataFrame, claim: dict) -> tuple[dict, dict]:
    r = check.plan_check(frame, claim["diff"])
    found = r["matched"]
    counted = compare.tally(frame, found.pairs)
    verdict = r["verdict"]
    births = counted["births"]["members"]
    needed = int(round(births * ((1.96 + 0.8416) * r["se"] / SETTLE_GAIN) ** 2, -2))
    held = _held(verdict, claim, r)
    gap_name, gap = r["worst"]
    label = report.LABELS["unalike" if verdict == "hold" and gap > report.LIMIT else verdict]
    shown = {
        "plan": name,
        "verdict": verdict,
        "label": label,
        "pairs": len(found.pairs),
        "members_per_100": r["members_per_100"],
        "others_per_100": r["others_per_100"],
        "diff": r["diff"],
        "low": r["low"],
        "high": r["high"],
        "range_words": report.span(r["low"], r["high"]),
        "cost": compare.cost_difference(frame, found.pairs, check.FEE, check.SEED),
        "sentence": _sentence(name, verdict, r, len(found.pairs), needed),
        "held": held,
        "tally": counted,
        "no_partner": len(found.unmatched),
        "outside": len(found.outside),
        "balance": [{"feature": compare.NAMES[k], "gap": abs(v)} for k, v in r["gaps"].items()],
        "worst": {"feature": compare.NAMES[gap_name], "gap": gap},
    }
    return shown, r


def _three_mothers(frame: pd.DataFrame, result: dict) -> dict | None:
    """A member who joined late, the mother last quarter's way put beside her, and the one this check does."""
    then = frame[frame["end_date"] <= check.LAST_QUARTER_END].reset_index(drop=True)
    old = compare.last_quarters_way(then, check.SEED)["pairs"]
    new = {frame["person_id"].iat[p.member]: p for p in result["matched"].pairs}
    best = None
    for p in old:
        member, other = then.iloc[p.member], then.iloc[p.other]
        match = new.get(member["person_id"])
        if match is None or other["outcome"] != "birth" or member["outcome"] != "birth":
            continue
        joined = int(member["member_day"] // 7)
        if not (other["end_week"] < 37 and other["end_week"] < joined and member["end_week"] >= 37):
            continue
        third = frame.iloc[match.other]
        if third["outcome"] != "birth" or not np.isnan(third["member_day"]):
            continue
        order = (abs(joined - 33), abs(other["end_week"] - 31), member["person_id"])
        if best is None or order < best[0]:
            best = (order, joined, int(member["end_week"]), int(other["end_week"]), int(third["end_week"]))
    if best is None:
        return None
    _, joined, birth, before, now = best
    return {"joined": joined, "member_birth": birth, "old_birth": before, "new_birth": now}


def _moved(how: str, frames: dict, results: dict) -> str:
    if how == DEFAULT:
        return ""

    def members(definition):
        return sum(int(f["member_day"].notna().sum()) for f in frames[definition].values())

    change = members(how) - members(DEFAULT)
    if change < 0:
        people = (f"{-change:,} members fewer: they gave birth, left the plan or stopped before "
                  f"a {'third' if how == 'third_talk' else 'first'} talk.")
    else:
        people = f"{change:,} members more: they signed up and had no talk during that pregnancy."
    turned = [
        f"plan {b['plan']} changes from “{a['label']}” to “{b['label']}”"
        for a, b in zip(results[DEFAULT], results[how], strict=True)
        if a["label"] != b["label"]
    ]
    verdicts = "; ".join(turned) if turned else "all three verdicts stay"
    return f"{people} {verdicts[0].upper()}{verdicts[1:]}."


def build(work: Path, seed: int = generator.PAGE_SEED) -> dict:
    raw, _ = generator.make(seed=seed)
    by_definition = tables.run(raw, work)
    frames = {
        how: {name: f[f["plan"] == name].reset_index(drop=True) for name in ("A", "B", "C")}
        for how, f in by_definition.items()
    }
    claims = {name: check.last_quarter_claim(frames[DEFAULT][name]) for name in ("A", "B", "C")}
    rows, checks = {}, {}
    for how, plans in frames.items():
        done = [_plan(name, f, claims[name]) for name, f in plans.items()]
        rows[how] = [shown for shown, _ in done]
        checks[how] = done
    records = json.loads(years.PATH.read_text())
    out = {"default": DEFAULT, "fee": check.FEE, "claims": {}, "results": {}}
    for name, claim in claims.items():
        out["claims"][name] = {"diff": claim["diff"], "words": f"{report.figure(claim['diff'])} early births in 100"}
    for how, plan_rows in rows.items():
        index = [r["plan"] for r in plan_rows].index("B")
        out["results"][how] = {
            "member_from": how,
            "counts_from": WHEN[how],
            "plans": plan_rows,
            "moved": _moved(how, frames, rows),
            "mothers": _three_mothers(frames[how]["B"], checks[how][index][1]),
            "counts": years.counts(records, how),
        }
    return out


def main() -> None:
    with tempfile.TemporaryDirectory() as work:
        out = build(Path(work))
    PATH.write_text(json.dumps(out, indent=1, allow_nan=False))
    for how, result in out["results"].items():
        print(how, [(r["plan"], r["label"], round(r["diff"], 2), round(r["low"], 2), round(r["high"], 2),
                     r["pairs"]) for r in result["plans"]])
        print(" ", result["moved"], result["mothers"])
    print({k: round(v["diff"], 2) for k, v in out["claims"].items()})


if __name__ == "__main__":
    sys.exit(main())
