"""What to say first: template text for the lead product of one account."""

from __future__ import annotations

PITCH = {
    "Email": (
        "phishing and account takeover in the mail your staff already use",
        "Who handles a suspicious message today, and how long does it take?"),
    "Endpoint": (
        "ransomware and malware on laptops and servers",
        "How many devices are there, and which of them has nobody patched lately?"),
    "Mobile": (
        "risky apps, links and networks on the phones people work from",
        "Which work data can be opened on a personal phone?"),
    "Browser": (
        "data leaving and fake sign-in pages inside the browser",
        "Which web apps hold customer data, and can staff paste it anywhere?"),
}
OBJECTIONS = [
    ("“Our mail suite already filters.”", "Keep it. Ask for two weeks in watch-only mode and compare what each one caught."),
    ("“No budget this year.”", "Ask what one day with staff locked out would cost, and when the next budget is set."),
    ("“Our IT provider decides.”", "Good: ask for an introduction and bring them into the next call."),
]


OPENERS = {
    "phishing incident last month": "After a phishing attempt, many teams take a second look at their mail protection.",
    "current vendor renews soon": "A renewal is a good moment to compare what you pay for with what you need.",
    "added seats this quarter": "New people and new devices are a good moment to check what protects them.",
    "staff moved to remote work": "With people working away from the office, more work happens on networks you do not control.",
    "moved key work into web apps": "When key work moves into web apps, the browser becomes the place to protect.",
}


def play(a: dict) -> dict:
    risk, first = PITCH[a["product"]]
    if a["partner"]:
        channel = f"Call {a['partner']} first and agree who speaks to the customer."
    elif a["signal"]:
        channel = "Phone first, email the same day."
    else:
        channel = "Email first, phone two days later."
    opener = f"{OPENERS[a['signal']]}\n\n" if a["signal"] in OPENERS else ""
    return {
        "channel": channel,
        "questions": [
            f"Environment: you run {a['mail']} for about {a['seats']} people. What protects it now?",
            "Priority: what would hurt most if it stopped for a day?",
            f"Pain: {first}",
            "Current tools: what do you pay for, and when does it renew?",
            "Buying: who signs, who advises, and what has to happen before then?",
        ],
        "objections": [{"they_say": q, "answer": s} for q, s in OBJECTIONS],
        "email": f"Subject: {a['account']}: a question about {a['product'].lower()} security\n\nHello,\n\n{opener}"
                 f"We help companies of about {a['seats']} people with {risk}.\n\n{first}\n\n"
                 "Would 20 minutes next week suit you? I can show it on your own setup.\n\nThank you",
    }
