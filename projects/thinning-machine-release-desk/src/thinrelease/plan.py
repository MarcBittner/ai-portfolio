"""One season of engineering work against the teams that have to do it. Invented program."""
TEAMS = {"hardware": ("Hardware", 3), "embedded": ("Embedded and edge", 2), "vision": ("Computer vision", 3),
         "data": ("Data and reporting", 2), "app": ("Operator app", 2), "field": ("Field reliability", 2)}
SEASON_WEEKS = 20
RAMP_WEEKS = 4

# (name, kind, due week, {team: engineer-weeks})
WORK = [
    ("Sealed camera housing for dust and wash-down", "commitment", 10, {"hardware": 20, "field": 6}),
    ("Self-check that catches camera drift on the machine", "commitment", 12, {"vision": 10, "embedded": 12}),
    ("Production report in the partner's format", "commitment", 8, {"data": 12, "app": 4}),
    ("Offline queue that survives days without signal", "commitment", 9, {"embedded": 10, "data": 6}),
    ("Spare kits and swap procedure for remote units", "commitment", 14, {"field": 16, "hardware": 8}),
    ("Operator screen for prescription warnings", "commitment", 16, {"app": 18, "vision": 4}),
    ("Species from the stem image", "investment", 20, {"vision": 46, "data": 14}),
    ("Next compute board", "investment", 20, {"hardware": 36, "embedded": 22}),
    ("Replay rig: rerun a field day against a new release", "investment", 20, {"data": 22, "vision": 10}),
]


def schedule(hires: dict[str, int], invest_pct: int) -> dict:
    """Each team splits its week between commitments and investments; either side takes what the other leaves."""
    left = [dict(w[3]) for w in WORK]
    done: list[int | None] = [None] * len(WORK)
    share = invest_pct / 100
    for week in range(1, 105):
        for team, (_, people) in TEAMS.items():
            capacity = people + (hires.get(team, 0) * min(1.0, max(0, week - RAMP_WEEKS) / RAMP_WEEKS))
            spare = capacity
            for kind, limit in (("commitment", capacity * (1 - share)), ("investment", capacity * share),
                                ("commitment", capacity), ("investment", capacity)):
                for i, w in sorted(enumerate(WORK), key=lambda e: e[1][2]):
                    if w[1] != kind or not left[i].get(team):
                        continue
                    # one job cannot absorb more than three people a week
                    used = min(limit, spare, left[i][team], 3)
                    left[i][team] -= used
                    limit -= used
                    spare -= used
        for i in range(len(WORK)):
            if done[i] is None and all(v <= 1e-9 for v in left[i].values()):
                done[i] = week
        if all(done):
            break
    items = [{"name": n, "kind": k, "due": due, "finish": done[i], "late_weeks": max(0, (done[i] or 105) - due),
              "teams": [TEAMS[t][0] for t in need]} for i, (n, k, due, need) in enumerate(WORK)]
    teams = []
    for t, (label, people) in TEAMS.items():
        need = sum(w[3].get(t, 0) for w in WORK)
        have = people * SEASON_WEEKS + hires.get(t, 0) * max(0, SEASON_WEEKS - RAMP_WEEKS * 1.5)
        teams.append({"team": t, "label": label, "people": people, "hires": hires.get(t, 0),
                      "load_pct": round(100 * need / have)})
    return {
        "items": items, "teams": teams, "season_weeks": SEASON_WEEKS, "ramp_weeks": RAMP_WEEKS,
        "invest_pct": invest_pct,
        "late_commitments": sum(i["kind"] == "commitment" and i["late_weeks"] > 0 for i in items),
        "late_investments": sum(i["kind"] == "investment" and i["late_weeks"] > 0 for i in items),
    }
