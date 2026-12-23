"""Invented fab data."""

CD_SPEC = (280, 320)  # critical dimension in tenths of a nanometre
PARTICLE_LIMIT = 40
QUEUE_LIMIT_HOURS = 8

SUBCLASSES = {
    "automotive": "high_reliability",
    "medical": "high_reliability",
    "high_reliability": "lot",
    "consumer": "lot",
    "engineering": "lot",
}
GRADES = ("automotive", "medical", "consumer", "engineering")

CHAMBERS = {"ETCH-1A": "ETCH-1", "ETCH-1B": "ETCH-1", "ETCH-2A": "ETCH-2", "ETCH-2B": "ETCH-2"}

# Daily particle monitor wafers per chamber: (baseline, last five days).
MONITORS = {
    "ETCH-1A": ([11, 14, 12, 13, 15, 12, 11, 14, 13, 12], [13, 12, 14, 11, 13]),
    "ETCH-1B": ([12, 10, 13, 12, 11, 14, 12, 13, 11, 12], [12, 13, 11, 14, 12]),
    "ETCH-2A": ([13, 12, 11, 14, 12, 13, 12, 11, 13, 12], [19, 24, 27, 31, 36]),
    "ETCH-2B": ([14, 12, 13, 11, 12, 13, 14, 12, 11, 13], [12, 11, 13, 12, 14]),
}

COLUMNS = ("lot_id", "grade", "step", "chamber", "cd", "particles", "queue_hours")
LOTS = [
    dict(zip(COLUMNS, row))
    for row in [
        ("L-4101", "consumer", "gate etch", "ETCH-1A", 301, 14, 3),
        ("L-4102", "automotive", "gate etch", "ETCH-2A", 309, 33, 4),
        ("L-4103", "engineering", "gate etch", "ETCH-1A", 298, 57, 2),
        ("L-4104", "medical", "gate etch", "ETCH-1B", None, 18, 5),
        ("L-4105", "automotive", "gate etch", "ETCH-2A", 312, 29, 11),
        ("L-4106", "consumer", "contact etch", "ETCH-2A", 327, 62, 6),
        ("L-4107", "consumer", "contact etch", "ETCH-2B", 296, 22, 12),
        ("L-4108", "engineering", "gate etch", "ETCH-2A", None, 48, 3),
        ("L-4109", "medical", "contact etch", "ETCH-2B", 303, 46, 2),
        ("L-4110", "automotive", "contact etch", "ETCH-1B", 294, 16, 4),
        ("L-4111", "engineering", "gate etch", "ETCH-2A", 305, 51, 7),
        ("L-4112", "consumer", "gate etch", "ETCH-2A", 315, 44, 5),
    ]
]
