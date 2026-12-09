"""Find the stage that holds back each engineering team's delivery from lead-time data and set a measurable target."""

from __future__ import annotations

NAME = "delivery-bottleneck-finder"
TITLE = "Engineering delivery bottleneck finder"
TAGLINE = "Each team's median lead time is split into stages. A model proposes the one stage to fix first and a 90-day target; code recomputes the shares and the target from the numbers before anything is committed to."
INPUT_LABEL = "Median hours per stage, last quarter"
PLAN_LABEL = "Improvement plan for the engineering managers"
APPROVE_LABEL = "Commit the targets to the team OKRs (simulated)"
MAX_TOKENS = 260
Rejected = type("Rejected", (Exception,), {})

STAGES = ("coding", "review_wait", "ci", "qa", "release_wait")
FIX = {
    "review_wait": "AI-assisted first-pass review, a review rota with a same-day response rule, and a limit on change size",
    "ci": "split and parallelise the pipeline, cache dependencies, and quarantine flaky tests",
    "qa": "automate the regression suite that is run by hand today and let agents draft the missing tests",
    "release_wait": "move to a daily automated release with an automatic rollback instead of a weekly manual window",
}


def _t(name, coding, review, ci, qa, rel):
    return {"team": name, "coding": coding, "review_wait": review, "ci": ci, "qa": qa, "release_wait": rel}


def _case(cid, title, blurb, teams, guided=False):
    lines = [f"{t['team']:10} coding {t['coding']}h  review wait {t['review_wait']}h  CI {t['ci']}h  QA {t['qa']}h  release wait {t['release_wait']}h" for t in teams]
    lines.append("rule: the bottleneck is the largest stage other than coding; share is stage hours * 100 / total hours, rounded down; target is 60 percent of the stage hours, rounded down; if the two largest non-coding stages are within 5 points of share there is no single bottleneck")
    return {"id": cid, "title": title, "blurb": blurb, "guided": guided, "teams": teams, "body": "\n".join(lines)}


CASES = [
    _case("q4-org-review", "Three teams, one quarter", "Linear and CI timings for three teams of an organisation of about sixty engineers.",
          [_t("Payments", 20, 41, 6, 10, 12), _t("Booking", 30, 8, 22, 14, 9), _t("Growth", 25, 10, 5, 9, 30)], guided=True),
    _case("slow-reviews", "One team stuck waiting for review", "A platform team ships small changes that sit for days before anyone looks.",
          [_t("Platform", 12, 52, 7, 6, 8)]),
    _case("slow-pipeline", "One team stuck in CI and QA", "A mobile team with a slow pipeline and a manual regression pass.",
          [_t("Mobile", 24, 9, 31, 18, 10)]),
    _case("flat-profile", "No single bottleneck", "Waiting time is spread evenly. Picking one stage would be a guess.",
          [_t("Data", 20, 14, 13, 14, 12)]),
]
ABSTAIN = {"flat-profile": "the two largest waiting stages are within 5 points of each other; look at scope and team structure before picking a stage"}


def _truth_team(t: dict) -> dict | None:
    total = sum(t[s] for s in STAGES)
    ranked = sorted(STAGES[1:], key=lambda s: (-t[s], s))
    share = {s: t[s] * 100 // total for s in STAGES}
    if share[ranked[0]] - share[ranked[1]] < 5:
        return None
    b = ranked[0]
    return {"bottleneck": b, "share_pct": share[b], "target_hours": t[b] * 60 // 100, "total": total}


def truth(case: dict) -> dict | None:
    out = {}
    for t in case["teams"]:
        r = _truth_team(t)
        if r is None:
            return None
        out[t["team"]] = r
    return out


def deterministic(case: dict) -> dict | None:
    t = truth(case)
    if t is None:
        return None
    return {"teams": {k: {x: v[x] for x in ("bottleneck", "share_pct", "target_hours")} for k, v in t.items()}}


def prompt(case: dict) -> tuple[str, str]:
    return ("You advise a director of engineering. Reply with one JSON object only: "
            '{"teams":{team name: {"bottleneck":"review_wait"|"ci"|"qa"|"release_wait","share_pct":integer,"target_hours":integer}}}. '
            "Apply the rule in the data exactly.", case["body"])


def verify(case: dict, p: dict) -> dict:
    t = truth(case)
    checks = []

    def chk(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})
        if not ok:
            raise Rejected(f"{name}: {detail}")

    tm = p.get("teams")
    chk("every team covered", isinstance(tm, dict) and set(tm) == set(t), f"teams {sorted(t)}; proposal covers {sorted(tm) if isinstance(tm, dict) else tm!r}")
    for k, v in t.items():
        e = tm[k]
        chk(f"{k} stage", isinstance(e, dict) and e.get("bottleneck") == v["bottleneck"], f"largest non-coding stage is {v['bottleneck']}; proposal says {e.get('bottleneck') if isinstance(e, dict) else e!r}")
        chk(f"{k} share", e.get("share_pct") == v["share_pct"], f"{v['bottleneck']} is {v['share_pct']} percent of {v['total']}h; proposal says {e.get('share_pct')}")
        chk(f"{k} target", e.get("target_hours") == v["target_hours"], f"60 percent of the stage is {v['target_hours']}h; proposal says {e.get('target_hours')}")
    return {"checks": checks, "summary": ", ".join(f"{k}: {v['bottleneck']} {v['share_pct']}%" for k, v in t.items())}


def plan(case: dict, p: dict, result: dict) -> list[str]:
    by = {t["team"]: t for t in case["teams"]}
    s = []
    for k, e in p["teams"].items():
        b = e["bottleneck"]
        s.append(f"{k}: fix {b.replace('_', ' ')} first, {by[k][b]}h to {e['target_hours']}h by day 90 ({e['share_pct']}% of lead time). Approach: {FIX[b]}.")
    s.append("review the same numbers weekly with the engineering managers; change one stage at a time so the effect is visible")
    return s


def _p(team, b, share, target):
    return {team: {"bottleneck": b, "share_pct": share, "target_hours": target}}


_OK = {"Payments": ("review_wait", 46, 24), "Booking": ("ci", 26, 13), "Growth": ("release_wait", 37, 18)}
_ALL = {k: {"bottleneck": v[0], "share_pct": v[1], "target_hours": v[2]} for k, v in _OK.items()}
BAD_PROPOSALS = [
    {"id": "picks-coding", "case": "q4-org-review", "title": "Blames coding time",
     "proposal": {"teams": {**_ALL, "Booking": {"bottleneck": "coding", "share_pct": 36, "target_hours": 18}}}},
    {"id": "wrong-share", "case": "q4-org-review", "title": "Share of lead time miscalculated",
     "proposal": {"teams": {**_ALL, "Payments": {"bottleneck": "review_wait", "share_pct": 60, "target_hours": 24}}}},
    {"id": "target-too-bold", "case": "q4-org-review", "title": "Promises to halve the stage in ninety days",
     "proposal": {"teams": {**_ALL, "Growth": {"bottleneck": "release_wait", "share_pct": 37, "target_hours": 3}}}},
    {"id": "skips-a-team", "case": "q4-org-review", "title": "Leaves out the Growth team",
     "proposal": {"teams": {k: v for k, v in _ALL.items() if k != "Growth"}}},
    {"id": "wrong-stage", "case": "slow-pipeline", "title": "Picks QA when CI is larger",
     "proposal": {"teams": {"Mobile": {"bottleneck": "qa", "share_pct": 19, "target_hours": 10}}}},
]

README = {
    "blurb": "A director of engineering is asked to raise delivery speed and predictability across many teams, and the first question is always the same: where does the time go? This page takes each team's median hours per stage (coding, review wait, CI, QA, release wait), names the one stage to fix first and sets a 90-day target. A model proposes; code recomputes the share of lead time and the target from the numbers and rejects a proposal that disagrees. A team whose waiting time is spread evenly gets no answer, because picking a stage would be a guess. Committing the targets is simulated.",
    "try": [
        "**Three teams, one quarter.** Press \"Run it\": Payments waits on review, Booking on CI, Growth on release. Each gets a different first move and a number to hit by day 90.",
        "**One team stuck waiting for review** and **one stuck in CI and QA:** the same rule points at different stages.",
        "**No single bottleneck.** The page declines and says what to look at instead.",
        "**Bad proposals.** Five wrong plans (blaming coding time, a wrong share, a target too bold, a missing team, the wrong stage). Each is rejected with the reason.",
    ],
    "why": [
        "Coding time is the work itself, so the rule looks for the waiting stage that holds work back.",
        "A target is a number recomputed from the data, so a manager can be held to it and an agent cannot inflate it.",
        "Fix one stage at a time: the effect shows up in the same weekly numbers.",
    ],
    "tech": [
        "**Rule:** bottleneck = largest non-coding stage; share = hours * 100 / total, rounded down; target = 60 percent of the stage, rounded down; two largest stages within 5 points means no answer.",
        "**Verifier:** all teams covered; stage, share and target equal the recomputed values.",
        "**Playbook:** each stage maps to a stated fix (review rota with AI first pass, pipeline parallelism, automated regression, daily automated release).",
    ],
}
