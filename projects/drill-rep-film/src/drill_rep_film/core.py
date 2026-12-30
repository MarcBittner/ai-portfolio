"""Drill checklists and the scoring of one filmed session. The video itself never reaches the server."""

MIN_GAP_S = 0.3
MAX_REPS = 60

DRILLS = {
    "serve-receive": {
        "id": "serve-receive",
        "sport": "Volleyball",
        "name": "Serve receive",
        "outcomes": [
            {"points": 3, "label": "3 · setter has every option"},
            {"points": 2, "label": "2 · setter has two options"},
            {"points": 1, "label": "1 · high ball only"},
            {"points": 0, "label": "0 · aced or shanked"},
        ],
        "good_from": 2,
        "goal_pct": 75,
        "checks": [
            {"id": "feet", "label": "Feet set before contact", "cue": "Beat the ball to the spot, then stop."},
            {"id": "early", "label": "Platform out early", "cue": "Hands together before the ball crosses the net."},
            {"id": "angle", "label": "Platform faces the target", "cue": "Turn the forearms to the setter, not the hips."},
            {"id": "low", "label": "Stays low through contact", "cue": "Hold the knee bend until the ball is gone."},
        ],
    },
    "form-shooting": {
        "id": "form-shooting",
        "sport": "Basketball",
        "name": "Form shooting",
        "outcomes": [{"points": 1, "label": "Made"}, {"points": 0, "label": "Missed"}],
        "good_from": 1,
        "goal_pct": 70,
        "checks": [
            {"id": "base", "label": "Balanced base", "cue": "Feet under the shoulders before the ball rises."},
            {"id": "elbow", "label": "Elbow under the ball", "cue": "Elbow points at the rim."},
            {"id": "follow", "label": "Holds the follow-through", "cue": "Freeze the wrist until the ball lands."},
            {"id": "land", "label": "Lands where the jump began", "cue": "Jump straight up, land on the same marks."},
        ],
    },
}


class Rejected(ValueError):
    pass


def check_reps(drill_id: str, duration: float, reps: list[dict]) -> dict:
    drill = DRILLS.get(drill_id)
    if drill is None:
        raise Rejected(f"unknown drill: {drill_id}")
    if not 1 <= len(reps) <= MAX_REPS:
        raise Rejected(f"a session holds 1 to {MAX_REPS} reps")
    points = {o["points"] for o in drill["outcomes"]}
    checks = {c["id"] for c in drill["checks"]}
    last = None
    for n, rep in enumerate(reps, 1):
        if not 0 <= rep["t"] <= duration:
            raise Rejected(f"rep {n} is outside the film")
        if last is not None and rep["t"] - last < MIN_GAP_S:
            raise Rejected(f"rep {n} is out of order or marked twice")
        last = rep["t"]
        if rep["points"] not in points:
            raise Rejected(f"rep {n}: {rep['points']} is not an outcome of this drill")
        if set(rep["missed"]) - checks:
            raise Rejected(f"rep {n}: unknown checkpoint")
    return drill


def summarize(drill: dict, reps: list[dict], previous_pct: int | None = None) -> dict:
    top = max(o["points"] for o in drill["outcomes"])
    total = sum(r["points"] for r in reps)
    pct = round(100 * total / (top * len(reps)))
    streak = best = 0
    for r in reps:
        streak = streak + 1 if r["points"] >= drill["good_from"] else 0
        best = max(best, streak)
    missed = [
        {"id": c["id"], "label": c["label"], "cue": c["cue"], "count": sum(c["id"] in r["missed"] for r in reps)}
        for c in drill["checks"]
    ]
    worst = max(missed, key=lambda m: m["count"])
    return {
        "reps": len(reps),
        "pct": pct,
        "average": round(total / len(reps), 2),
        "best_streak": best,
        "clean": sum(not r["missed"] for r in reps),
        "goal_pct": drill["goal_pct"],
        "met_goal": pct >= drill["goal_pct"],
        "change": None if previous_pct is None else pct - previous_pct,
        "missed": [m for m in missed if m["count"]],
        "focus": worst if worst["count"] else None,
    }
