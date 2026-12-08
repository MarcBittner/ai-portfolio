"""Synthetic workspace: three fictional organisations, their members and six
meetings. The `gold` block is the hand-written answer key the eval scores against."""

from __future__ import annotations

import uuid

NS = uuid.UUID("6f1d2c0e-0b1a-4c55-9a52-5d1e0b1a7e01")


def uid(*parts: str) -> str:
    return str(uuid.uuid5(NS, "/".join(parts)))


ORGS = [
    {"slug": "harbor", "name": "Harbor Literacy Foundation", "kind": "board"},
    {"slug": "riverside", "name": "Riverside Learning Trust", "kind": "board"},
    {"slug": "northfield", "name": "Northfield Fund", "kind": "funder"},
]

USERS = [
    {"org": "harbor", "name": "Maya Chen", "role": "chair"},
    {"org": "harbor", "name": "Tom Okafor", "role": "secretary"},
    {"org": "harbor", "name": "Priya Raman", "role": "member"},
    {"org": "harbor", "name": "Leo Brandt", "role": "observer"},
    {"org": "riverside", "name": "Ana Souza", "role": "chair"},
    {"org": "riverside", "name": "Ben Hart", "role": "secretary"},
    {"org": "riverside", "name": "Ines Duarte", "role": "member"},
    {"org": "northfield", "name": "Grace Liu", "role": "funder_viewer"},
]

GRANTS = [("northfield", "harbor")]

DEMO_PASSWORD = "demo-pass"


def email(name: str) -> str:
    first, last = name.lower().split()
    return f"{first}.{last}@example.test"


MEETINGS = [
    {
        "key": "h-board", "org": "harbor", "title": "Board meeting, Q4", "date": "2026-11-12",
        "shared": True,
        "lines": [
            ("Maya Chen", "Let's begin. We have quorum."),
            ("Tom Okafor", "Minutes of the October meeting were circulated. Motion to approve."),
            ("Priya Raman", "Seconded."),
            ("Maya Chen", "Motion carried, minutes approved."),
            ("Priya Raman", "The grant report for the literacy programme is due to the funder by "
                            "5 December. I'll finish the draft by 28 November."),
            ("Tom Okafor", "The auditors still need the signed engagement letter. I will send it "
                           "to Dana by Friday."),
            ("Maya Chen", "Treasurer's report: reserves stand at 14 months of operating costs."),
            ("Leo Brandt", "As an observer I would flag that the donation page is slow."),
            ("Maya Chen", "Priya, can you look into donation page vendor options?"),
            ("Priya Raman", "Yes, happy to."),
            ("Maya Chen", "Resolved: the board approves the 2027 budget of 412,000 as presented."),
            ("Maya Chen", "Action: Tom to file the updated conflict of interest forms before the "
                          "next meeting."),
            ("Maya Chen", "Meeting closed."),
        ],
        "gold": {
            "items": [(5, "Priya", "2026-11-28"), (6, "Tom", "2026-11-13"), (9, "Priya", None),
                      (12, "Tom", None)],
            "decisions": [4, 11],
        },
    },
    {
        "key": "h-comp", "org": "harbor", "title": "Governance committee (confidential)",
        "date": "2026-10-08", "shared": False,
        "lines": [
            ("Maya Chen", "Opening. This is a confidential session on the executive director's "
                          "pay review."),
            ("Priya Raman", "Benchmarks put the role at the 60th percentile. The proposed "
                            "adjustment is 4 percent."),
            ("Tom Okafor", "I'll draft the offer letter amendment and send it to Maya by "
                           "20 October."),
            ("Maya Chen", "Agreed, we proceed with the 4 percent adjustment."),
            ("Leo Brandt", "Noted."),
            ("Maya Chen", "Priya will schedule the whistleblower policy review in January."),
            ("Maya Chen", "Closed."),
        ],
        "gold": {
            "items": [(3, "Tom", "2026-10-20"), (6, "Priya", None)],
            "decisions": [4],
        },
    },
    {
        "key": "h-fin", "org": "harbor", "title": "Finance committee", "date": "2026-09-10",
        "shared": True,
        "lines": [
            ("Tom Okafor", "Reserve policy draft attached."),
            ("Maya Chen", "Priya, please confirm the investment account custodian by 30 "
                          "September."),
            ("Priya Raman", "Will do."),
            ("Tom Okafor", "Motion to adopt the reserve policy at six months minimum. Seconded "
                           "by Maya. Motion carried."),
            ("Maya Chen", "Tom will circulate the revised policy to the full board by "
                          "15 September."),
            ("Maya Chen", "We should probably revisit insurance cover at some point."),
            ("Maya Chen", "Priya has taken on the insurance broker review."),
            ("Maya Chen", "Tom will be travelling in October, so send him papers early."),
            ("Maya Chen", "Done."),
        ],
        "gold": {
            "items": [(2, "Priya", "2026-09-30"), (5, "Tom", "2026-09-15"), (7, "Priya", None)],
            "decisions": [4],
        },
    },
    {
        "key": "r-board", "org": "riverside", "title": "Trustees meeting", "date": "2026-11-19",
        "shared": False,
        "lines": [
            ("Ana Souza", "Welcome. Quorum confirmed."),
            ("Ben Hart", "After-school enrolment is up 18 percent on last term."),
            ("Ana Souza", "Ben, can you prepare the enrolment dashboard for the December "
                          "meeting?"),
            ("Ines Duarte", "I will contact three candidate trainers and report back by "
                            "3 December."),
            ("Ana Souza", "Confidential: the former finance officer's settlement is capped at "
                          "31,500. Resolved: the trustees approve the settlement."),
            ("Ben Hart", "I'll update the safeguarding register by end of month."),
            ("Ana Souza", "Meeting closed."),
        ],
        "gold": {
            "items": [(3, "Ben", None), (4, "Ines", "2026-12-03"), (6, "Ben", "2026-11-30")],
            "decisions": [5],
        },
    },
    {
        "key": "r-fund", "org": "riverside", "title": "Fundraising committee",
        "date": "2026-10-22", "shared": False,
        "lines": [
            ("Ines Duarte", "The spring gala venue has quoted 9,200."),
            ("Ana Souza", "Agreed, book the venue."),
            ("Ben Hart", "Action: Ines to send the sponsor letters by 31 October."),
            ("Ana Souza", "Ben will confirm catering numbers by Friday."),
            ("Ines Duarte", "The previous venue contract was agreed in 2023."),
            ("Ana Souza", "Closed."),
        ],
        "gold": {
            "items": [(2, None, None), (3, "Ines", "2026-10-31"), (4, "Ben", "2026-10-23")],
            "decisions": [2],
        },
    },
]
