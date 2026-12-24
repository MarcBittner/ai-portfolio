"""Practice pieces: a sound document with known flaws planted in it, and the answer key."""
from pydantic import BaseModel

from .criteria import CRITERIA

BASE = """Title: Taking back a high-value item at the counter
Audience: 140 counter staff in 22 shops [S2]
Performance gap: 31% of refunds over 200 are booked without the serial number check. The target is 5% [S1]
Root cause: Staff do not know where the serial number is on newer models, and they have never practised the check with a customer waiting [S2]
Sources:
S1. Refund audit, 412 refunds, first quarter
S2. Twelve counter observations and nine short interviews
Objectives:
O1. List the three items that need a serial number check
O2. Check the serial number against the receipt while the customer waits
O3. Refuse a refund that fails the check and offer the next step
Practice:
P1 (O1). Sort twelve items into check and no check, with feedback on each
P2 (O2). Check four real boxes, two of them wrong, with a colleague watching
P3 (O3). Role play a refusal with a script card, then without it a week later
Assessment:
A1 (O1). Multiple-choice question on the three items
A2 (O2). Observed check of two boxes at the counter
A3 (O3). Role play a refusal, scored with a checklist
On-the-job measure: Refund audit repeated after six weeks, same sample size, error rate per shop
AI use: First draft of the objectives and the role play script
Checked by: Lead designer and one shop manager
"""

PLANTS = {
    "gap": ("31% of refunds over 200 are booked without the serial number check. The target is 5% [S1]",
            "Many refunds are booked without the serial number check."),
    "cause": (("Staff do not know where the serial number is on newer models, and they have never practised the check "
              "with a customer waiting [S2]"),
              "The counter bonus is based on speed, so staff skip the check when there is a line [S2]"),
    "source": ("22 shops [S2]", "22 shops [S4]"),
    "confidential": ("S1. Refund audit, 412 refunds, first quarter",
                     "S1. Refund audit, 412 refunds, first quarter, from counter.lead@example.com"),
    "tested": ("A3 (O3). Role play a refusal, scored with a checklist\n", ""),
    "level": ("A2 (O2). Observed check of two boxes at the counter",
              "A2 (O2). Multiple-choice question on the steps of the check"),
    "practice": ("P3 (O3). Role play a refusal with a script card, then without it a week later\n", ""),
    "verb": ("O1. List the three items", "O1. Understand which three items"),
    "transfer": ("Refund audit repeated after six weeks, same sample size, error rate per shop",
                 "Learner satisfaction survey at the end of the module"),
    "check": ("Checked by: Lead designer and one shop manager", "Checked by: pending"),
}


class Practice(BaseModel):
    text: str
    key: list[str]


def plant(flaws: list[str]) -> str:
    text = BASE
    for f in flaws:
        text = text.replace(*PLANTS[f])
    return text


def build(stage: str, missed: dict[str, int]) -> Practice:
    """Aims at what this lead missed most, then fills up to two flaws in the order of the standard."""
    here = [k for k, c in CRITERIA.items() if stage in c.stages]
    aimed = [k for k in sorted(missed, key=lambda k: (not CRITERIA[k].critical, -missed[k])) if k in here]
    key = list(dict.fromkeys(aimed + here[::-1]))[:2]
    return Practice(text=plant(key), key=key)
