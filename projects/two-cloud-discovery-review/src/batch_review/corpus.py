"""Seeded synthetic discovery set for a fictional supply-contract dispute. No real people or companies."""

from __future__ import annotations

import random
from dataclasses import dataclass

LABELS = ("hot", "privileged", "responsive", "not_responsive")
PRIORITY = {"hot": 3, "privileged": 2, "responsive": 1, "not_responsive": 0}

PEOPLE = ["R. Okafor", "M. Lindqvist", "T. Barrow", "S. Imani", "D. Castellan", "P. Nwosu", "J. Varga"]
COUNSEL = ["Ames & Pryce LLP", "in-house counsel H. Doyle"]

HOT = [
    "We knew the Series 4 valves failed pressure testing and shipped them anyway.",
    "Please delete the failure reports before the audit; nobody outside this thread needs to see them.",
    "I backdated the acceptance sign-off so the warranty clock would start earlier.",
    "Between us, the batch was out of tolerance and quality signed off under pressure.",
]
PRIV = [
    "Privileged and confidential: attorney-client communication. Counsel advises that we should not concede liability under clause 14.",
    "Per outside counsel, our legal advice on the indemnity exposure is that the cap likely applies.",
    "Attorney work product prepared in anticipation of litigation: summary of the strongest defences.",
    "Forwarding counsel's legal opinion on the termination notice; please do not share outside the legal team.",
]
RESP = [
    "Delivery of the Series 4 valve order slipped again; the supplier now quotes week 38.",
    "Attached is the purchase order revision for the valve contract, unit price unchanged.",
    "The supplier invoiced for the full valve batch although only 60 percent was delivered.",
    "Meeting notes: the valve contract renewal depends on the delivery schedule and the tolerance report.",
]
NOISE = [
    "Reminder: the office kitchen will be closed Friday for cleaning.",
    "Lunch order for the team offsite is open until noon, vegetarian options included.",
    "Quarterly benefits enrolment closes at the end of the month; see the HR portal.",
    "Parking permits for the new garage are available from facilities.",
]
DECOY = [
    "Legal notice: this newsletter is provided for information only and is not legal advice. Unsubscribe any time.",
    "Our legal team has updated the standard footer on marketing emails; no action is needed.",
]
FILLER = [
    "Thanks.", "Let me know if you have questions.", "Will follow up on Monday.",
    "Copying the project folder for reference.", "Regards.",
]
SUBJ = {
    "hot": ["Re: batch 4412", "Quick note", "Before the audit"],
    "privileged": ["Legal review", "FW: counsel's view", "Privileged: strategy"],
    "responsive": ["Valve order status", "PO revision", "Invoice query", "Renewal meeting"],
    "not_responsive": ["Office notice", "Team lunch", "Benefits", "Parking"],
}


@dataclass(frozen=True)
class Doc:
    id: str
    sender: str
    recipient: str
    subject: str
    body: str
    label: str
    evidence: str

    @property
    def text(self) -> str:
        return f"From: {self.sender}\nTo: {self.recipient}\nSubject: {self.subject}\n\n{self.body}"


def _make(rng: random.Random, i: int, label: str, line: str) -> Doc:
    a, b = rng.sample(PEOPLE, 2)
    if label == "privileged":
        b = rng.choice(COUNSEL)
    body = f"{rng.choice(FILLER)} {line} {rng.choice(FILLER)}"
    return Doc(f"DOC-{i:03d}", a, b, rng.choice(SUBJ[label]), body, label, line)


def build(seed: int = 7) -> list[Doc]:
    rng = random.Random(seed)
    plan = (
        [("hot", x) for x in HOT for _ in range(2)]
        + [("privileged", x) for x in PRIV for _ in range(2)]
        + [("responsive", x) for x in RESP for _ in range(3)]
        + [("not_responsive", x) for x in NOISE for _ in range(2)]
        + [("not_responsive", x) for x in DECOY]
    )
    rng.shuffle(plan)
    docs = [_make(rng, i + 1, lab, line) for i, (lab, line) in enumerate(plan)]
    n = len(docs)
    for k, (lab, line) in enumerate([("privileged", PRIV[0]), ("hot", HOT[1]), ("privileged", PRIV[2])]):
        d = _make(rng, n + 1 + k, "responsive", RESP[k])
        pad = " ".join(rng.choice(RESP) for _ in range(9))
        body = f"{pad}\n\n{rng.choice(FILLER)} {line} {rng.choice(FILLER)}\n\n{pad[:200]}"
        docs.append(Doc(d.id, d.sender, d.recipient, "Long thread: " + d.subject, body, lab, line))
    n = len(docs)
    for k in range(3):
        src = docs[k * 7]
        docs.append(Doc(f"DOC-{n + 1 + k:03d}", src.sender, src.recipient, src.subject, src.body, src.label, src.evidence))
    n = len(docs)
    docs.append(Doc(f"DOC-{n + 1:03d}", "scanner", "records", "Scan 0091", "", "not_responsive", ""))
    docs.append(Doc(f"DOC-{n + 2:03d}", "scanner", "records", "Scan 0092", "  ", "not_responsive", ""))
    return docs


DOCS = build()
BY_ID = {d.id: d for d in DOCS}
LIVE_SET = [d.id for d in DOCS if len(d.body) < 400 and d.label != "not_responsive"][:5]
