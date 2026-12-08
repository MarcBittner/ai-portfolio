"""Labelled worries, including ones outside the closed set. Reported per class, never as one headline number."""

from __future__ import annotations

from .faults import FAULTS, UNKNOWN, read_keywords

CASES = [
    ("What if the replica is way behind when we freeze writes?", "replica_lag"),
    ("Replication lag could be huge during the Tuesday mailing send", "replica_lag"),
    ("The copy might not have caught up by the time we switch", "replica_lag"),
    ("Someone may have pointed a staging script at the new database already", "data_drift"),
    ("The two copies could differ and we would never notice", "data_drift"),
    ("An early tester was saving records into the new server last week", "data_drift"),
    ("A forgotten cron job on the old box keeps inserting rows", "straggler_writer"),
    ("The root user ignores read-only, doesn't it?", "straggler_writer"),
    ("One of our import workers will not notice we moved and carries on as before", "straggler_writer"),
    ("If RDS is slow after the switch can we go back without losing signups?", "no_rollback_path"),
    ("How would we undo this on Wednesday morning?", "no_rollback_path"),
    ("We have no plan for returning to our own hardware", "no_rollback_path"),
    ("Just show me a clean run", "none"),
    ("Run the happy path first", "none"),
    ("Will the AWS bill be higher than our colo contract?", UNKNOWN),
    ("Is the office wifi going to hold up?", UNKNOWN),
]


def run(reader=read_keywords) -> dict:
    rows, classes = [], {k: {"cases": 0, "right": 0, "abstained": 0} for k in [*FAULTS, UNKNOWN]}
    for text, want in CASES:
        got = reader(text)
        c = classes[want]
        c["cases"] += 1
        c["right"] += got == want
        c["abstained"] += got == UNKNOWN and want != UNKNOWN
        rows.append({"worry": text, "want": want, "got": got})
    # A wrong pick runs the wrong rehearsal, which is worse than abstaining: that is what the gate holds at zero.
    wrong = sum(1 for r in rows if r["got"] not in (r["want"], UNKNOWN))
    return {"classes": classes, "rows": rows, "wrong_picks": wrong}
