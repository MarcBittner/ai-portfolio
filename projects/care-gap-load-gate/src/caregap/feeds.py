"""Invented nightly claim files. The same seed always produces the same rows."""

import datetime as dt
import random

from .models import Patient

FILES = {
    "clean": ("A normal file", "plan_claims_nightly.csv"),
    "renamed": ("Lab renamed its A1c code", "plan_claims_lab_change.csv"),
    "truncated": ("File cut off part way", "plan_claims_partial.csv"),
    "reversals": ("Plan starts cancelling claims", "plan_claims_reversals.csv"),
}
NIGHT_ROWS = 3000
CODES = [("99213", 40), ("G0438", 10), ("G0439", 15), ("83036", 20), ("BP-CHECK", 15)]
NEW_LAB_CODE = "HBA1C-POC"


def build(scenario, batch_id):
    members = list(Patient.objects.order_by("member_id").values_list("member_id", "diabetic"))
    diabetics = [m for m, diabetic in members if diabetic]
    rng = random.Random(20261222)
    codes, weights = zip(*CODES, strict=True)
    lines = []
    for n in range(NIGHT_ROWS):
        code = rng.choices(codes, weights)[0]
        member = rng.choice(diabetics) if code == "83036" else rng.choice(members)[0]
        day = dt.date(2026, 12, 22) - dt.timedelta(days=rng.randrange(1, 9))
        lines.append([f"N{n:06d}", member, code, day, False])
    # A resent file keeps its claim keys, so the merge skips every row the second time.
    if scenario == "renamed":
        for line in lines:
            line[0] = "L" + line[0][1:]
            if line[2] == "83036":
                line[2] = NEW_LAB_CODE
    elif scenario == "truncated":
        lines = [["T" + line[0][1:], *line[1:]] for line in lines[: NIGHT_ROWS * 35 // 100]]
    elif scenario == "reversals":
        for i, line in enumerate(lines):
            line[0] = "R" + line[0][1:]
            line[4] = i % 25 == 0
    return [tuple(line) for line in lines]
