"""Fictional high school: 7 periods, 8 teachers, 15 courses, 96 students, 28 sections."""

PERIODS = (1, 2, 3, 4, 5, 6, 7)
MAX_LOAD = 5

COURSES = {
    "ALG1": ("Algebra I", "math", "class", 2),
    "GEO": ("Geometry", "math", "class", 2),
    "ALG2": ("Algebra II", "math", "class", 1),
    "CALC": ("Calculus", "math", "class", 1),
    "BIO": ("Biology", "sci", "lab", 2),
    "CHEM": ("Chemistry", "sci", "lab", 2),
    "PHYS": ("Physics", "sci", "lab", 2),
    "ENG9": ("English 9", "eng", "class", 2),
    "ENG10": ("English 10", "eng", "class", 2),
    "USH": ("US History", "hist", "class", 2),
    "GOV": ("Government", "hist", "class", 2),
    "PE": ("Physical Education", "elec", "gym", 2),
    "HLTH": ("Health", "elec", "class", 2),
    "SPA1": ("Spanish I", "elec", "class", 2),
    "SPA2": ("Spanish II", "elec", "class", 2),
}

ROOMS = {"R101": ("class", 30), "R102": ("class", 30), "R103": ("class", 30), "R104": ("class", 30),
         "LAB1": ("lab", 24), "LAB2": ("lab", 24), "GYM": ("gym", 40)}

TEACHERS = {
    "T1": {"name": "Ms Alvarez", "certs": ("ALG1", "GEO"), "unavailable": ()},
    "T2": {"name": "Mr Brooks", "certs": ("ALG2", "CALC", "GEO"), "unavailable": ()},
    "T3": {"name": "Ms Chen", "certs": ("BIO", "CHEM"), "unavailable": ()},
    "T4": {"name": "Mr Diaz", "certs": ("ENG9", "ENG10"), "unavailable": ()},
    "T5": {"name": "Ms Evans", "certs": ("USH", "GOV"), "unavailable": ()},
    "T6": {"name": "Mr Foster", "certs": ("PE", "HLTH"), "unavailable": ()},
    "T7": {"name": "Ms Green", "certs": ("SPA1", "SPA2"), "unavailable": ()},
    "T8": {"name": "Mr Hall", "certs": ("PHYS", "ALG2", "BIO"), "unavailable": ()},
}

DEMAND = {"math": (("ALG1", 30), ("GEO", 28), ("ALG2", 26), ("CALC", 12)),
          "sci": (("BIO", 36), ("CHEM", 32), ("PHYS", 28)),
          "eng": (("ENG9", 48), ("ENG10", 48)),
          "hist": (("USH", 54), ("GOV", 42))}
ELECTIVES = (("PE", 60), ("HLTH", 50), ("SPA1", 46), ("SPA2", 36))
N_STUDENTS = 96


def _spread(weights: tuple[tuple[str, int], ...], n: int) -> list[str]:
    """Deterministic interleaved list of n course codes in proportion to weights."""
    total = sum(w for _, w in weights)
    credit = {c: 0.0 for c, _ in weights}
    out = []
    for _ in range(n):
        for c, w in weights:
            credit[c] += w / total
        pick = max(weights, key=lambda cw: (credit[cw[0]], cw[0]))[0]
        credit[pick] -= 1
        out.append(pick)
    return out


def _students() -> list[tuple[str, tuple[str, ...]]]:
    cols = {g: _spread(w, N_STUDENTS) for g, w in DEMAND.items()}
    elec = _spread(ELECTIVES, N_STUDENTS * 2)
    out = []
    for i in range(N_STUDENTS):
        a, b = elec[2 * i], elec[2 * i + 1]
        if a == b:
            b = next(c for c, _ in ELECTIVES if c != a and c != elec[(2 * i + 3) % len(elec)])
        req = tuple(cols[g][(i * 5) % N_STUDENTS] for g in ("math", "sci", "eng", "hist")) + (a, b)
        out.append((f"P{i + 1:02d}", req))
    return out


STUDENTS = _students()
