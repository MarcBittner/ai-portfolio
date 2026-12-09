"""Three fictional firms: readiness answers (0 none, 1 ad hoc, 2 in place, 3 measured) and the asks."""

QUESTIONS = [
    ("data", "D1", "Research, deal and investor documents sit in searchable systems"),
    ("data", "D2", "Documents carry access rights a tool can respect"),
    ("governance", "G1", "A written policy says which data may go to which AI tool"),
    ("governance", "G2", "A named person approves new AI uses and keeps a register of them"),
    ("security", "S1", "Single sign-on and logging cover the tools staff use"),
    ("security", "S2", "Material non-public information is walled off and tracked"),
    ("workflow", "W1", "Repeated processes are written down with an owner"),
    ("workflow", "W2", "Someone measures how long those processes take"),
    ("people", "P1", "Staff have been trained on what AI may and may not do"),
    ("people", "P2", "A leader has time set aside to drive adoption"),
    ("vendors", "V1", "New software goes through a security and terms review"),
    ("vendors", "V2", "Contracts state whether a vendor may train on firm data"),
]

FIRMS = {
    "hedge": {
        "name": "Larkspur Capital (fictional long/short fund, 40 people)",
        "answers": {"D1": 2, "D2": 1, "G1": 0, "G2": 0, "S1": 2, "S2": 2, "W1": 1, "W2": 0,
                    "P1": 0, "P2": 1, "V1": 2, "V2": 1},
        "memo": (
            "Analysts spend about 12 hours a week summarising public earnings call transcripts. "
            "The PM wants a bot that reads expert network call notes and drafts trade ideas. "
            "Investor relations rewrites the same DDQ answers for each allocator, maybe 8 hours a week. "
            "Operations breaks reconciliation against the prime broker takes 10 hours a week. "
            "Someone asked if an agent could place orders on its own when a signal fires."
        ),
    },
    "pe": {
        "name": "Marlow Ridge Partners (fictional private equity firm, 65 people)",
        "answers": {"D1": 1, "D2": 2, "G1": 2, "G2": 2, "S1": 2, "S2": 2, "W1": 2, "W2": 1,
                    "P1": 1, "P2": 2, "V1": 2, "V2": 2},
        "memo": (
            "Deal teams spend 15 hours a week pulling terms out of data room contracts. "
            "Portfolio companies send monthly KPI packs that finance retypes, about 9 hours a week. "
            "We want first drafts of investment committee memos from the confidential deal files. "
            "Marketing would like help drafting posts about public announcements."
        ),
    },
    "family": {
        "name": "Quill Harbor Office (fictional single family office, 9 people)",
        "answers": {"D1": 1, "D2": 0, "G1": 0, "G2": 0, "S1": 0, "S2": 1, "W1": 1, "W2": 0,
                    "P1": 0, "P2": 0, "V1": 1, "V2": 0},
        "memo": (
            "Capital call notices arrive by email and we key them in by hand, 5 hours a week. "
            "The principal wants a chat assistant that knows every family member's tax returns. "
            "It would be good if software could wire capital calls automatically. "
            "We read a lot of public market commentary and want a weekly digest."
        ),
    },
}
