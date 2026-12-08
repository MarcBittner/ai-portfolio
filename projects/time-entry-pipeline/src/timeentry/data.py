"""Synthetic matters and activity days. Everything is fictional; days are generated
from a seed so the labelled eval set is reproducible to the digit."""

from __future__ import annotations

import random
from dataclasses import asdict, dataclass

MATTERS: dict[str, dict] = {
    "2024-CV-0412": {
        "name": "Harbor Logistics v. Delmar Freight (litigation)",
        "strong": ["0412", "harbor logistics", "summary judgment", "deposition", "interrogator"],
        "weak": ["delmar", "harbor", "motion", "discovery", "exhibit"],
    },
    "2024-TX-0188": {
        "name": "Delmar Freight master services agreement",
        "strong": ["0188", "master services", "msa", "indemnification", "redline"],
        "weak": ["delmar", "carrier", "liability cap", "schedule"],
    },
    "2024-ES-0071": {
        "name": "Okafor estate plan",
        "strong": ["0071", "okafor", "pour-over", "revocable trust"],
        "weak": ["will", "trustee", "beneficiary", "estate"],
    },
    "2024-CO-0230": {
        "name": "Brightwater Series B financing",
        "strong": ["0230", "brightwater", "term sheet", "series b", "cap table"],
        "weak": ["investor", "preferred", "closing"],
    },
    "2024-EM-0305": {
        "name": "Lindqvist employment claim",
        "strong": ["0305", "lindqvist", "eeoc", "wrongful termination"],
        "weak": ["severance", "personnel file", "charge"],
    },
}

NON_BILLABLE = ["newsletter", "expense report", "lunch", "parking", "timesheet reminder", "ce webinar"]

# (source, title, detail, ambiguous). Ambiguous templates only name the shared client.
TEMPLATES: dict[str, list[tuple[str, str, str, bool]]] = {
    "2024-CV-0412": [
        ("doc", "Delmar MSJ opposition v3.docx", "Edited argument section on summary judgment standard", False),
        ("email", "Re: Harbor Logistics deposition schedule", "Confirm 0412 deposition dates with opposing counsel", False),
        ("doc", "Exhibit index - Harbor v Delmar.xlsx", "Updated exhibit list for discovery production", False),
        ("call", "Call with expert witness", "Discussed damages model for Harbor Logistics case 0412", False),
        ("browser", "Westlaw - summary judgment carrier liability", "Research on summary judgment standard", False),
        ("email", "Delmar follow-ups", "Following up on the open items from Delmar", True),
        ("doc", "Delmar notes.docx", "Call notes, action items", True),
        ("doc", "Memo: indemnification and liability cap", "Researched whether the MSA terms limit the Harbor Logistics defense", False),
    ],
    "2024-TX-0188": [
        ("doc", "Delmar MSA redline v5.docx", "Redlined indemnification and liability cap in the master services agreement", False),
        ("email", "Re: MSA schedule B carrier rates", "Matter 0188 schedule B comments sent to Delmar procurement", False),
        ("call", "Call with Delmar procurement", "Walked through the MSA indemnification changes, 0188", False),
        ("browser", "Indemnification clause precedents", "Reviewed carrier indemnification language for the MSA", False),
        ("email", "Delmar follow-ups", "Following up on the open items from Delmar", True),
        ("doc", "Delmar notes.docx", "Call notes, action items", True),
    ],
    "2024-ES-0071": [
        ("doc", "Okafor revocable trust draft.docx", "Drafted pour-over provisions for the Okafor revocable trust", False),
        ("email", "Re: Okafor beneficiary designations", "Client confirms beneficiary list, matter 0071", False),
        ("call", "Call with Mrs. Okafor", "Reviewed trustee succession and the will signing date", False),
        ("calendar", "Okafor will signing", "Estate planning signing appointment, 0071", False),
    ],
    "2024-CO-0230": [
        ("doc", "Brightwater term sheet v2.docx", "Marked up Series B term sheet liquidation preference", False),
        ("email", "Re: Series B cap table", "Brightwater cap table with updated preferred shares, 0230", False),
        ("call", "Call with lead investor counsel", "Negotiated Series B closing conditions for Brightwater", False),
        ("browser", "NVCA model docs", "Checked preferred stock terms for the Series B", False),
    ],
    "2024-EM-0305": [
        ("doc", "Lindqvist EEOC position statement.docx", "Drafted facts section for the EEOC charge response, 0305", False),
        ("email", "Re: Lindqvist personnel file", "Requested the personnel file for the wrongful termination review", False),
        ("call", "Call with Ms. Lindqvist", "Discussed severance offer and timeline of the termination", False),
        ("calendar", "Lindqvist mediation prep", "EEOC mediation preparation session, 0305", False),
    ],
}
NOISE_TEMPLATES = [
    ("email", "Firm newsletter: December", "Weekly firm newsletter and holiday party"),
    ("browser", "Expense report portal", "Submit expense report for parking"),
    ("calendar", "Lunch", "Lunch"),
    ("email", "Timesheet reminder", "Timesheet reminder: entries due Friday"),
    ("browser", "CE webinar signup", "CE webinar on ethics credits"),
]
DUR = {"doc": (8, 25), "email": (2, 6), "call": (6, 30), "calendar": (30, 60), "browser": (3, 12)}


@dataclass
class Event:
    id: str
    start: int
    dur: int
    source: str
    title: str
    detail: str
    gold: str | None = None
    ambiguous: bool = False


def hhmm(minute: int) -> str:
    m = 8 * 60 + minute
    return f"{m // 60:02d}:{m % 60:02d}"


def generate_day(seed: int, sessions: int = 7) -> list[Event]:
    rng = random.Random(seed)
    events: list[Event] = []
    clock = rng.randint(0, 20)
    last = ""
    for _ in range(sessions):
        if rng.random() < 0.3:
            src, title, detail = rng.choice(NOISE_TEMPLATES)
            dur = rng.randint(*DUR[src])
            events.append(Event(f"e{len(events)+1}", clock, dur, src, title, detail, "NB"))
            clock += dur + rng.randint(1, 5)
        choices = [m for m in MATTERS if m != last]
        mid = rng.choice(choices)
        last = mid
        for _ in range(rng.randint(2, 4)):
            src, title, detail, amb = rng.choice(TEMPLATES[mid])
            dur = rng.randint(*DUR[src])
            events.append(Event(f"e{len(events)+1}", clock, dur, src, title, detail, mid, amb))
            clock += dur + rng.randint(0, 5)
        clock += rng.randint(18, 45)
    return events


def events_json(events: list[Event]) -> list[dict]:
    out = []
    for e in events:
        d = asdict(e)
        d.pop("gold")
        d.pop("ambiguous")
        d["time"] = hhmm(e.start)
        out.append(d)
    return out


GUIDED_SEED = 7
