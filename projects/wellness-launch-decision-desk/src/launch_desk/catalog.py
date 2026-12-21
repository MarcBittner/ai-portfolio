"""Synthetic experiments and launch checklists for a self-care and game app."""

CHECKLIST = [
    ("flag", "Behind a feature flag with a named owner"),
    ("kill", "Kill switch tested in staging"),
    ("events", "Analytics events defined before build"),
    ("a11y", "Accessibility and reduced-motion review"),
    ("rollback", "Rollback plan written and rehearsed"),
]

MIN_PER_ARM = 2000
ALPHA = 0.05
GUARDRAIL_MAX_RISE = 0.005

FEATURES = [
    {
        "id": "F1", "name": "Daily check-in streak freeze",
        "idea": "Let a user skip one day without losing the streak.",
        "primary": "7-day return rate",
        "control": {"n": 6200, "primary": 1488, "optout": 124},
        "variant": {"n": 6150, "primary": 1624, "optout": 117},
        "feedback": {"positive": 41, "neutral": 12, "negative": 4},
        "checklist": {"flag": True, "kill": True, "events": True, "a11y": True, "rollback": True},
    },
    {
        "id": "F2", "name": "Friend cheer notifications",
        "idea": "Notify a user when a friend completes a self-care task.",
        "primary": "7-day return rate",
        "control": {"n": 5800, "primary": 1392, "optout": 110},
        "variant": {"n": 5850, "primary": 1521, "optout": 205},
        "feedback": {"positive": 22, "neutral": 9, "negative": 27},
        "checklist": {"flag": True, "kill": True, "events": True, "a11y": True, "rollback": False},
    },
    {
        "id": "F3", "name": "Guided thought-reframe exercise",
        "idea": "A short CBT reframing flow after a low mood check-in.",
        "primary": "exercise completion rate",
        "control": {"n": 1500, "primary": 390, "optout": 31},
        "variant": {"n": 1480, "primary": 428, "optout": 29},
        "feedback": {"positive": 18, "neutral": 10, "negative": 3},
        "checklist": {"flag": True, "kill": True, "events": False, "a11y": True, "rollback": True},
    },
    {
        "id": "F4", "name": "Pet outfit shop",
        "idea": "Spend in-app points on outfits for the companion pet.",
        "primary": "7-day return rate",
        "control": {"n": 6000, "primary": 1440, "optout": 118},
        "variant": {"n": 6020, "primary": 1451, "optout": 121},
        "feedback": {"positive": 30, "neutral": 25, "negative": 8},
        "checklist": {"flag": True, "kill": True, "events": True, "a11y": False, "rollback": True},
    },
]
BY_ID = {f["id"]: f for f in FEATURES}
