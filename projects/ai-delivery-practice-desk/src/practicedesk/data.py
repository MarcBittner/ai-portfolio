"""Invented teams, work items, tool candidates and projects."""

from . import standards


def seed():
    rules = standards.seed_rules()
    old = dict(rules)
    old["R3"] = {**rules["R3"], "version": 2, "text": "Add tests where practical."}
    drifted = standards.render(old, "copilot").replace(
        f"- [R5 v2] {rules['R5']['text']}\n", "- Small changes may be merged without review.\n")
    teams = [
        ("video", "Live Video", "claude", standards.render(rules, "claude")),
        ("app", "Fan Mobile App", "copilot", drifted),
        ("stats", "Stats Platform", "codex",
         "# Stats notes\n\n- Prefer short functions.\n- Let the agent pick the approach and start coding.\n"),
        ("commerce", "Ticketing and Commerce", "claude",
         standards.render(rules, "claude").replace(f"- [R6 v1] {rules['R6']['text']}\n", "")),
        ("pmo", "Program Delivery", "rovo",
         f"# Rovo agent\n\n- [R4 v1] {rules['R4']['text']}\n- Post the status report to the channel automatically.\n"),
    ]
    items = [
        ("W-101", "Game-night replay clips in the app", "Fan Mobile App", "Priya", "spec",
         "Fans can replay the last scoring play.\nShould feel fast.", "", 0, 4, 60),
        ("W-102", "Live box score cache", "Stats Platform", "Diego", "plan",
         "AC1: a score change shows within 2 seconds\nAC2: a stale cache is never served after a correction",
         "", 0, 9, 80),
        ("W-103", "Seat upgrade checkout", "Ticketing and Commerce", "Mei", "build",
         "AC1: a held seat expires after 8 minutes\nAC2: a card is charged once\nAC3: refunds restore the seat",
         "Sam", 2, 74, 60),
        ("W-104", "Caption sync for the player", "Live Video", "Omar", "review",
         "AC1: captions stay within 0.5 s of audio\nAC2: captions survive an ad break", "Lena", 2, 31, 60),
    ]
    candidates = [
        ("Pull request review agent", 46, {"quality": 82, "time": 74, "cost": 68, "fit": 80}, True, True),
        ("Spec drafting assistant", 12, {"quality": 85, "time": 80, "cost": 75, "fit": 70}, True, True),
        ("Autonomous ticket closer", 31, {"quality": 70, "time": 90, "cost": 55, "fit": 40}, False, True),
        ("Test generator plugin", 38, {"quality": 55, "time": 66, "cost": 60, "fit": 35}, True, True),
        ("Meeting-to-risk-log agent", 27, {"quality": 76, "time": 72, "cost": 82, "fit": 65}, True, True),
    ]
    projects = [
        ("LIVE", "Live video player refresh", 14, 12, 2, 2, 3900, 6000, 286000, 9.5, 6.1, 5, 3, 22, 7, 34,
         [6, 7, 5, 6, 8, 7]),
        ("APP", "Fan app season launch", 18, 9, 3, 1, 5400, 4500, 352000, 11.0, 10.2, 7, 9, 31, 24, 58,
         [7, 9, 4, 8, 6, 5]),
        ("STAT", "Stats feed rebuild", 11, 5, 1, 0, 1200, 3000, 214000, 12.5, 12.0, 4, 4, 18, 18, 40,
         [5, 4, 6, 5, 3, 5]),
        ("TIX", "Playoff ticketing", 12, 10, 2, 2, 3100, 4000, 241000, 8.0, 5.4, 6, 4, 26, 9, 21,
         [6, 5, 7, 6, 6, 7]),
    ]
    project_keys = [
        "code", "name", "devs", "devs_active", "tpms", "tpms_active",
        "token_cost", "token_budget", "people_cost", "cycle_before", "cycle_now", "defects_before",
        "defects_now", "admin_before", "admin_now", "items_left", "weekly_done",
    ]
    return {
        "rules": rules,
        "teams": {t[0]: {"id": t[0], "name": t[1], "tool": t[2], "content": t[3]} for t in teams},
        "items": {
            i[0]: dict(zip(("id", "title", "team", "author", "stage", "spec", "plan_approver", "tests", "spend",
                            "budget"), i, strict=True), reviewer="")
            for i in items
        },
        "candidates": [
            {"name": n, "tasks": t, "scores": s,
             "gates": {"does not train on our code": a, "fan data stays in our region": b}}
            for n, t, s, a, b in candidates
        ],
        "projects": {p[0]: {**dict(zip(project_keys, (*p[:-1], p[-1]), strict=True)), "weeks_to_date": w,
                            "approved_report": None}
                     for p, w in zip(projects, (7, 8, 10, 4), strict=True)},
    }
