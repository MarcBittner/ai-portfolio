"""Leader-facing aggregates. Takes the TELEMETRY connection only: there is no path from
here to a transcript, a name or a user id.

Cells with fewer than K contributing people are suppressed, and a suppressed team is also
left out of the org totals so it cannot be recovered by subtraction.
"""

import random
import sqlite3
import statistics

from coachtel.skills import SKILLS

K = 3
BASE_WEEKS = (1, 2)
RECENT_FROM = 5
BOOT = 2000


def _rows(tel: sqlite3.Connection):
    return tel.execute(
        "SELECT e.pid, e.team, e.week, e.skill, e.level FROM events e "
        "JOIN consent c ON c.pid = e.pid WHERE c.shared = 1"
    ).fetchall()


def _team_sizes(tel: sqlite3.Connection) -> dict[str, int]:
    return {r["team"]: r["n"] for r in tel.execute(
        "SELECT e.team, COUNT(DISTINCT e.pid) n FROM events e JOIN consent c ON c.pid=e.pid "
        "WHERE c.shared=1 GROUP BY e.team")}


def _person_score(rows, pid, weeks) -> float | None:
    """Mean over the person's sessions in the window of the mean skill level (0 for unseen skills)."""
    per_week: dict[int, dict[str, int]] = {}
    for r in rows:
        if r["pid"] == pid and r["week"] in weeks:
            per_week.setdefault(r["week"], {})[r["skill"]] = r["level"]
    if not per_week:
        return None
    return statistics.fmean(sum(v.values()) / len(SKILLS) for v in per_week.values())


def _boot_ci(deltas: list[float], seed: int) -> tuple[float, float]:
    rng = random.Random(seed)
    means = sorted(
        statistics.fmean(rng.choices(deltas, k=len(deltas))) for _ in range(BOOT)
    )
    return means[int(0.025 * BOOT)], means[int(0.975 * BOOT) - 1]


def improvement(rows, pids: list[str], seed: int = 7) -> dict:
    deltas = []
    for pid in pids:
        b = _person_score(rows, pid, BASE_WEEKS)
        r = _person_score(rows, pid, set(range(RECENT_FROM, 99)))
        if b is not None and r is not None:
            deltas.append(r - b)
    if len(deltas) < K:
        return {"n_users": len(deltas), "suppressed": True,
                "reason": f"fewer than {K} people with both a baseline and a recent window"}
    lo, hi = _boot_ci(deltas, seed)
    verdict = "sharper" if lo > 0 else "worse" if hi < 0 else "no clear change"
    return {"n_users": len(deltas), "suppressed": False, "delta": round(statistics.fmean(deltas), 3),
            "ci95": [round(lo, 3), round(hi, 3)], "verdict": verdict}


def rollup(tel: sqlite3.Connection) -> dict:
    rows = _rows(tel)
    sizes = _team_sizes(tel)
    shown = [t for t, n in sizes.items() if n >= K]
    hidden = [{"group": t, "n_users": sizes[t], "reason": f"fewer than {K} people share telemetry"}
              for t in sorted(sizes) if sizes[t] < K]
    pids_by_team: dict[str, list[str]] = {}
    for r in rows:
        pids_by_team.setdefault(r["team"], [])
        if r["pid"] not in pids_by_team[r["team"]]:
            pids_by_team[r["team"]].append(r["pid"])

    def mean_level(sel):
        per = {}
        for r in sel:
            per.setdefault((r["pid"], r["week"]), {})[r["skill"]] = r["level"]
        vals = [sum(v.values()) / len(SKILLS) for v in per.values()]
        return round(statistics.fmean(vals), 2) if vals else None

    weeks = sorted({r["week"] for r in rows})
    skill_grid = [
        {"team": t, "skill": s,
         "baseline": _skill_mean(rows, t, s, BASE_WEEKS),
         "recent": _skill_mean(rows, t, s, set(range(RECENT_FROM, 99)))}
        for t in shown for s in SKILLS
    ]
    trend = [
        {"team": t, "week": w, "mean": mean_level([r for r in rows if r["team"] == t and r["week"] == w])}
        for t in shown for w in weeks
    ]
    visible_pids = [p for t in shown for p in pids_by_team.get(t, [])]
    return {
        "k": K,
        "skills": list(SKILLS),
        "weeks": weeks,
        "teams": [{"team": t, "n_users": sizes[t],
                   "improvement": improvement(rows, pids_by_team[t], seed=11 + i)}
                  for i, t in enumerate(shown)],
        "org": {"n_users": len(visible_pids), "improvement": improvement(rows, visible_pids, seed=3)},
        "skill_grid": skill_grid,
        "trend": trend,
        "suppressed_groups": hidden,
    }


def _skill_mean(rows, team, skill, weeks) -> float | None:
    per = {}
    for r in rows:
        if r["team"] == team and r["week"] in weeks:
            per.setdefault((r["pid"], r["week"]), {})[r["skill"]] = r["level"]
    vals = [v.get(skill, 0) for v in per.values()]
    return round(statistics.fmean(vals), 2) if vals else None
