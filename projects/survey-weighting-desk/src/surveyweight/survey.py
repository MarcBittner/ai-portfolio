"""Invented survey of adults about a benefit program, with a deliberately skewed sample."""

import random

VARIABLES = {
    "age_group": {"label": "Age", "levels": {"18-34": (0.29, 0.14), "35-49": (0.25, 0.21), "50-64": (0.25, 0.29),
                                             "65+": (0.21, 0.36)}},
    "gender": {"label": "Gender", "levels": {"Women": (0.51, 0.60), "Men": (0.49, 0.40)}},
    "region": {"label": "Region", "levels": {"Metro": (0.46, 0.55), "North": (0.18, 0.17), "Central": (0.20, 0.18),
                                             "South": (0.16, 0.10)}},
    "education": {"label": "Education", "levels": {"No degree": (0.64, 0.45), "Degree": (0.36, 0.55)}},
}

QUESTIONS = {
    "heard": "Have you heard of the program?",
    "would_enroll": "Would you enroll if you qualified?",
}

_HEARD = {"18-34": -0.20, "35-49": -0.06, "50-64": 0.06, "65+": 0.17, "Metro": 0.05, "South": -0.14,
          "Central": -0.03, "Degree": 0.12}
_ENROLL = {"18-34": 0.14, "35-49": 0.08, "65+": -0.13, "South": 0.10, "Degree": -0.12, "Women": 0.04}


def sample(n: int = 1200, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for i in range(1, n + 1):
        row = {"id": i}
        for name, spec in VARIABLES.items():
            levels = list(spec["levels"])
            row[name] = rng.choices(levels, [spec["levels"][x][1] for x in levels])[0]
        traits = [row[name] for name in VARIABLES]
        row["heard"] = int(rng.random() < 0.46 + sum(_HEARD.get(t, 0) for t in traits))
        row["would_enroll"] = int(rng.random() < 0.52 + sum(_ENROLL.get(t, 0) for t in traits))
        rows.append(row)
    return rows
