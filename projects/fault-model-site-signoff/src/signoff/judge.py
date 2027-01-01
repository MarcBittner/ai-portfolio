"""The sign-off rule: from scored wafers to one verdict per customer site, with the reason and who acts."""
from dataclasses import dataclass, replace
from math import ceil

import pandas as pd

LEVELS = [round(0.05 * i, 2) for i in range(1, 20)]
RANK = {"go_live": 0, "beside": 1, "hold": 2}
SHOWN_RUNS = 12


@dataclass(frozen=True)
class Policy:
    max_disagree_pct: float = 0.5
    min_fault_lots: int = 6
    min_good_per_chamber: int = 50
    max_false_per_100: float = 3.0


@dataclass(frozen=True)
class SiteSetting:
    level: float = 0.5
    false_stop_cost: float = 1000
    missed_wafer_cost: float = 1000


def clean_rows(site_rows: pd.DataFrame) -> pd.DataFrame:
    """Wafers that can prove something: labelled, from a lot the model never saw, run after its last training wafer."""
    labelled = site_rows[site_rows["fault"].notna()].astype({"fault": bool})
    trained = site_rows[site_rows["in_training"]]
    if trained.empty:
        return labelled
    fresh_lot = ~labelled["lot"].isin(trained["lot"].unique())
    return labelled[fresh_lot & (labelled["started"] > trained["started"].max())]


def span_weeks(rows: pd.DataFrame) -> float:
    days = (rows["started"].max().normalize() - rows["started"].min().normalize()).days + 1
    return max(1.0, days / 7)


def tally(rows: pd.DataFrame, alarm: pd.Series, weeks: float, setting: SiteSetting) -> dict:
    false = int((alarm & ~rows["fault"]).sum())
    missed = int((~alarm & rows["fault"]).sum())
    cost = (false * setting.false_stop_cost + missed * setting.missed_wafer_cost) / weeks
    return {"false": false, "missed": missed, "caught": int((alarm & rows["fault"]).sum()), "cost_week": round(cost)}


def cost_curve(clean: pd.DataFrame, weeks: float, setting: SiteSetting, score: str) -> list[dict]:
    return [{"level": x, **tally(clean, clean[score] >= x, weeks, setting)} for x in LEVELS]


def _n(count: int, one: str, many: str | None = None) -> str:
    return f"{count:,} {one if count == 1 else many or one + 's'}"


def judge_site(rows: pd.DataFrame, setting: SiteSetting, policy: Policy, release_level: float,
               look_ahead: bool = True) -> dict:
    name = rows["site"].iloc[0]
    level = setting.level
    checks: list[dict] = []

    def check(key: str, title: str, state: str, text: str, severity: str, who: str, step: str) -> None:
        checks.append({"key": key, "title": title, "state": state, "text": text, "severity": severity,
                       "who": who, "step": step})

    # A missing score compares as "no alarm", so it has to count as a difference on its own.
    differs = ((rows["product_score"] >= level) != (rows["notebook_score"] >= level)) | rows["product_score"].isna()
    disagree, wafers = int(differs.sum()), len(rows)
    pct = 100 * disagree / wafers
    check("same_answer", "Product and notebook give the same alarm",
          "fail" if pct > policy.max_disagree_pct else "pass",
          f"{_n(disagree, 'wafer')} of {wafers:,} ({pct:.1f}%) get a different alarm. Allowed: {policy.max_disagree_pct:g}%.",
          "hold", "Software engineer", "Make the product calculate like the notebook, then compare the same wafers again.")

    clean = clean_rows(rows)
    good = clean[~clean["fault"]]
    faulty = int(clean["fault"].sum())
    fault_lots = int(clean.loc[clean["fault"], "lot"].nunique())
    weeks = span_weeks(clean) if len(clean) else None
    alarm = clean["product_score"] >= level
    chambers = []
    for chamber in sorted(rows["chamber"].unique()):
        good_here = good[good["chamber"] == chamber]
        false = int(alarm[good_here.index].sum())
        per_100 = round(100 * false / len(good_here), 1) if len(good_here) else None
        chambers.append({"name": chamber, "good": len(good_here), "false": false, "per_100": per_100,
                         "thin": len(good_here) < policy.min_good_per_chamber,
                         "too_noisy": len(good_here) > 0 and 100 * false / len(good_here) > policy.max_false_per_100})
    thin = [c["name"] for c in chambers if c["thin"]]
    short = max(0, policy.min_fault_lots - fault_lots)
    wait = ceil(short * weeks / fault_lots) if short and fault_lots else None

    if clean.empty:
        check("evidence", "Enough lots the model never saw", "fail",
              "No lot here is new to the model, so nothing shows how it treats new lots.", "beside", "Data scientist",
              "Retrain with whole lots kept apart, so that later lots are left for the test.")
    else:
        text = (f"{_n(fault_lots, 'fault lot')} from {_n(len(clean), 'wafer')} in lots it never saw. "
                f"Needed: {policy.min_fault_lots}.")
        if thin:
            text += f" Fewer than {policy.min_good_per_chamber} good wafers on {', '.join(thin)}."
        step = "Run beside today's limits and label the faults."
        if short:
            step = f"Run beside today's limits until {_n(short, 'more fault lot')} " + ("is" if short == 1 else "are")
            step += " labelled" + (f", about {_n(wait, 'week')} at the rate seen." if wait else ".")
        check("evidence", "Enough lots the model never saw", "fail" if short or thin else "pass", text, "beside",
              "Field engineer", step)
    enough = checks[-1]["state"] == "pass"

    moved = abs(level - release_level) > 1e-9
    check("level", "Alarm level fixed before the test", "fail" if moved else "pass",
          f"Moved from {release_level:.2f} to {level:.2f} after these wafers were seen. They picked the level, "
          "so they cannot also prove it." if moved else f"{level:.2f}, as the model was released.",
          "beside", "Field engineer",
          f"Keep the level at {level:.2f} and collect {_n(policy.min_fault_lots, 'new fault lot')} with it.")

    noisy = [c for c in chambers if c["too_noisy"]]
    worst = max((c for c in chambers if c["per_100"] is not None), key=lambda c: c["per_100"], default=None)
    compared = enough
    check("chambers", "No chamber stops too often", "open" if not compared else "fail" if noisy else "pass",
          "Too early to judge." if not compared else
          f"Worst is {worst['name']}: {worst['false']} false stops on {worst['good']} good wafers "
          f"({worst['per_100']:.1f} in 100). Allowed: {policy.max_false_per_100:g}.",
          "beside", "Data scientist",
          f"Find out why {', '.join(c['name'] for c in noisy)} looks different to the model. Its limits stay in charge.")

    model = tally(clean, alarm, weeks, setting) if weeks else None
    limits = tally(clean, clean["limits_alarm"], weeks, setting) if weeks else None
    saving = limits["cost_week"] - model["cost_week"] if weeks else None
    check("misses", "Lets no more faulty wafers through than today's limits",
          "open" if not compared else "fail" if model["missed"] > limits["missed"] else "pass",
          "Too early to judge." if not compared else
          f"Model lets {model['missed']} of {faulty} through, today's limits {limits['missed']}.",
          "hold", "Data scientist", "Retrain, or choose another alarm level below and prove it on new lots.")
    check("cost", "Costs less than today's limits",
          "open" if not compared else "fail" if saving <= 0 else "pass",
          "Too early to judge." if not compared else
          f"${model['cost_week']:,} a week against ${limits['cost_week']:,} with today's limits.",
          "hold", "Data scientist", "Retrain, or choose another alarm level below and prove it on new lots.")

    failed = [c for c in checks if c["state"] == "fail"]
    main = max(failed, key=lambda c: RANK[c["severity"]], default=None)
    score = "product_score"
    site = {
        "site": name, "verdict": main["severity"] if main else "go_live",
        "blocked_by": main["key"] if main else None, "reason": main["text"] if main else "Every check passes.",
        "who": main["who"] if main else "Field engineer",
        "step": main["step"] if main else "Install, and let the model stop tools.",
        "checks": checks, "wafers": wafers, "disagree": disagree, "disagree_pct": round(pct, 2),
        "clean_wafers": len(clean), "clean_lots": int(clean["lot"].nunique()), "faulty": faulty,
        "fault_lots": fault_lots, "weeks": round(weeks, 1) if weeks else None, "weeks_to_evidence": wait,
        "chambers": chambers, "model": model, "limits": limits, "saving_week": saving,
        "setting": {"level": level, "false_stop_cost": setting.false_stop_cost,
                    "missed_wafer_cost": setting.missed_wafer_cost},
    }
    if look_ahead:
        odd = rows[differs].tail(SHOWN_RUNS)
        site["disagree_runs"] = [
            {"run": r["run"], "chamber": r["chamber"], "notebook": round(float(r["notebook_score"]), 2),
             "product": None if pd.isna(r["product_score"]) else round(float(r["product_score"]), 2)}
            for r in odd.to_dict("records")]
        if site["blocked_by"] == "same_answer":
            fixed = judge_site(rows.assign(product_score=rows["notebook_score"]), setting, policy, release_level, False)
            site["after_fix"] = {k: fixed[k] for k in ("verdict", "reason", "saving_week", "who", "step")}
            score = "notebook_score"
        site["curve"] = cost_curve(clean, weeks, setting, score) if weeks else []
    return site


def judge(rows: pd.DataFrame, settings: dict[str, SiteSetting], policy: Policy, release_level: float) -> dict:
    sites = []
    for name, part in rows.groupby("site", sort=False):
        setting = settings.get(name) or replace(SiteSetting(), level=release_level)
        sites.append(judge_site(part, setting, policy, release_level))
    clean = pd.concat([clean_rows(part) for _, part in rows.groupby("site", sort=False)])
    faulty = clean[clean["fault"]]
    caught = int((faulty["notebook_score"] >= release_level).sum())
    work = [{"site": s["site"], "who": s["who"], "step": s["step"], "blocked_by": s["blocked_by"],
             "saving_week": s.get("after_fix", s)["saving_week"],
             "then": s["after_fix"]["verdict"] if "after_fix" in s else None}
            for s in sites if s["verdict"] != "go_live"]
    work.sort(key=lambda w: -(w["saving_week"] if w["saving_week"] is not None else float("-inf")))
    return {"sites": sites, "work": work,
            "unseen": {"faulty": len(faulty), "caught": caught,
                       "pct": round(100 * caught / len(faulty)) if len(faulty) else None}}
