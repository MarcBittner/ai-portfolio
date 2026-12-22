"""Hand-checked expected answers, plus a seeded stream of invented requests for the release-day forecast."""

import random


def _req(member, name, therapy, **kw):
    base = {
        "member": member,
        "name": name,
        "dob": "1971-03-09",
        "service": "lumbar MRI",
        "eligible": True,
        "red_flag": False,
        "urgent": False,
        "notes_attached": True,
        "therapy_weeks": therapy,
    }
    return base | kw


AUTH_GOLDEN = [
    (_req("M-1001", "Test Member Ash", 6), "approve", "exactly six weeks of therapy"),
    (_req("M-1002", "Test Member Birch", 8), "approve", "eight weeks of therapy"),
    (_req("M-1003", "Test Member Cedar", 5), "deny", "one week short, notes on file"),
    (_req("M-1004", "Test Member Dogwood", 5, notes_attached=False), "pend", "one week short, no notes"),
    (_req("M-1005", "Test Member Elm", 0, red_flag=True), "approve", "red-flag symptom"),
    (_req("M-1006", "Test Member Fir", 9, eligible=False), "deny", "coverage ended"),
    (_req("M-1007", "Test Member Ginkgo", 2, urgent=True), "deny", "urgent but short of therapy"),
    (_req("M-1008", "Test Member Hazel", 0, urgent=True, eligible=False), "deny", "urgent, coverage ended"),
    (_req("M-1009", "Test Member Ivy", 0, notes_attached=False), "pend", "no therapy, no notes"),
    (_req("M-1010", "Test Member Juniper", 6, notes_attached=False), "approve", "six weeks, notes missing"),
]

CODE_GOLDEN = [
    ({"member": f"M-20{i:02d}", "model_year": year, "icd10": icd}, expected, f"{icd} under the {year} model")
    for i, (year, icd, expected) in enumerate(
        [
            (2024, "E11.9", "HCC 38"),
            (2023, "E11.9", "HCC 19"),
            (2024, "I50.9", "HCC 226"),
            (2023, "I50.9", "HCC 85"),
            (2023, "J44.9", "HCC 111"),
            (2024, "J44.9", "HCC 280"),
        ],
        start=1,
    )
]


def sample_requests(n=2000, seed=7):
    rng = random.Random(seed)
    return [
        _req(
            f"S-{i:04d}",
            "Sample",
            rng.randint(0, 12),
            eligible=rng.random() > 0.04,
            red_flag=rng.random() < 0.05,
            urgent=rng.random() < 0.12,
            notes_attached=rng.random() > 0.2,
        )
        for i in range(n)
    ]
