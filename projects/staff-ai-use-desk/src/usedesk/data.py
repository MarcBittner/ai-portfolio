"""Invented teams, places, partners and people."""

CHECKS = [
    ("privacy", "Privacy", "What personal information goes in, and is it allowed to?"),
    ("security", "Security", "Where does the text go, who can read it, is it kept or trained on?"),
    ("accuracy", "Accuracy", "What happens when the answer is wrong, and who catches it?"),
    ("bias", "Bias", "Which languages, cultures or people could it serve worse?"),
    ("ip", "IP and Scripture text", "Do we hold the rights, and can it change Scripture wording?"),
]

RESTRICTED_PLACES = ["Vashal", "Orun Highlands", "Teshkara"]
PARTNERS = ["Lantern Fellowship", "Cedar Path Trust", "Harbor Translators"]

REQUESTS = [
    {"id": "field-reports", "team": "Ministry", "title": "Summarize partner field reports",
     "task": "Turn long monthly partner reports into a one page summary for leaders.",
     "people": 6, "runs": 8, "minutes": 45, "scripture": False,
     "sample": "Report from Lantern Fellowship in Vashal. Coordinator Daniel Mekonen (daniel.m@example.org, +44 7700 900123) says 40 readers now meet at 14 Mill Road on Fridays.",
     "prompt": "Summarize the report below in five bullets: progress, needs, risks, prayer points, next step. Use only what the report says. Keep the placeholders in square brackets as they are."},
    {"id": "donor-thanks", "team": "Advancement", "title": "Draft donor thank-you letters",
     "task": "Write a first draft of a thank-you letter that staff then edit.",
     "people": 5, "runs": 60, "minutes": 12, "scripture": False,
     "sample": "Thank Mrs. Ruth Calder (ruth.calder@example.com) for her gift of $2,500 toward audio Bibles.",
     "prompt": "Draft a warm, short thank-you letter for the gift described below. Do not invent results or promises. Keep the placeholders in square brackets as they are."},
    {"id": "back-translation", "team": "Translation", "title": "First-pass back-translation check",
     "task": "Flag verses where a back-translation drifts from the source, for a consultant to review.",
     "people": 9, "runs": 20, "minutes": 40, "scripture": True,
     "sample": "Compare: source 'the shepherd leaves the ninety-nine' with back-translation 'the herder keeps the ninety-nine'.",
     "prompt": "List places where the back-translation differs in meaning from the source. Do not rewrite either text. For each, quote both and say what differs. A consultant decides."},
    {"id": "invoice-coding", "team": "Finance", "title": "Suggest expense codes",
     "task": "Suggest an account code for each expense line before a person approves it.",
     "people": 3, "runs": 200, "minutes": 2, "scripture": False,
     "sample": "Taxi from the airport to the regional translation workshop, 38.00",
     "prompt": "Suggest one account code (travel, printing, software, events) for the expense below, with a one line reason. A person approves."},
    {"id": "policy-answers", "team": "HR", "title": "Answer staff handbook questions",
     "task": "Point staff to the handbook section that answers their question.",
     "people": 40, "runs": 4, "minutes": 10, "scripture": False,
     "sample": "How many days of leave carry over into next year?",
     "prompt": "Say which handbook topic answers the question below (leave, travel, benefits, conduct) and what the reader should check there. Do not state a policy number or rule you were not given."},
]

# Seeded pilots: weekly (week, users, uses, minutes saved per use, outputs checked, outputs needing fixes, confidence 1-5).
PILOTS = {
    "donor-thanks": [(1, 2, 14, 7, 14, 6, 2.8), (2, 4, 38, 8, 20, 5, 3.4), (3, 5, 55, 9, 20, 2, 4.0)],
    "invoice-coding": [(1, 2, 120, 1, 40, 14, 3.0), (2, 2, 90, 1, 40, 13, 2.7), (3, 1, 40, 1, 20, 8, 2.4)],
}

# Reviews already signed by a person: request -> check -> (risk, name, note).
SIGNED = {
    "donor-thanks": {k: ("low", "A. Okafor (data protection)", "Names and gift amounts are removed first.") for k, _, _ in CHECKS},
    "invoice-coding": {k: ("low", "J. Lindqvist (IT)", "A person approves every code.") for k, _, _ in CHECKS},
}
