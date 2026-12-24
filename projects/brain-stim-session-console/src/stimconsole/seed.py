"""Synthetic patients and their courses so far. No real people."""
import uuid

# code, age, motor threshold (% of stimulator output), planned sessions, sessions done, PHQ-9 first and latest
PATIENTS = [
    ("P-1042", 34, 52, 36, 14, 21, 12),
    ("P-1077", 51, 61, 36, 29, 19, 6),
    ("P-1103", 27, 48, 36, 8, 17, 15),
    ("P-1128", 63, 66, 36, 22, 23, 20),
    ("P-1150", 45, 55, 36, 35, 18, 4),
    ("P-1161", 39, 58, 36, 0, 20, 20),
]


def scores(done: int, first: int, latest: int) -> dict[int, int]:
    """PHQ-9 is taken at session 1 and then every fifth session."""
    if done == 0:
        return {}
    at = [1] + list(range(5, done + 1, 5))
    last = at[-1]
    return {n: round(first + (latest - first) * ((n - 1) / max(last - 1, 1))) for n in at}


def sessions(workspace: str):
    for code, _, _, _, done, first, latest in PATIENTS:
        taken = scores(done, first, latest)
        for number in range(1, done + 1):
            record_id = uuid.uuid5(uuid.NAMESPACE_OID, f"{workspace}/{code}/{number}")
            pauses = 1 if number % 7 == 3 else 0
            yield (workspace, record_id, code, number, 600, 600, pauses, 5.8 if pauses else 2.1,
                   "completed", taken.get(number))
