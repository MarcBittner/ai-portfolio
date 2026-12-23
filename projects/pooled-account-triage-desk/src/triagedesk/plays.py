"""Customer feedback grouped into themes, each matched to something the company already runs."""

THEMES = [
    ("rollout", "Rolling seats out past the first team", ("roll seats",), "Admin onboarding checklist",
     ["Send the checklist to the admin", "Book the next team's start date", "Recheck active seats in 2 weeks"]),
    ("security", "Security and data handling questions", ("security",), None,
     ["Write one data handling answer sheet", "Offer it before the review starts", "Log questions it did not answer"]),
    ("prompting", "Non-developers do not know what to ask", ("non-developers",), "Weekly webinar: everyday tasks",
     ["Invite the teams with low use", "Follow up with three tasks for their job", "Compare active seats after"]),
    ("reporting", "Usage reporting to defend the budget", ("usage reporting",), None,
     ["Draft a one page usage summary", "Send it monthly to the budget owner", "Ask what number they report upward"]),
    ("review", "Reviewing the coding agent's changes", ("coding agent",), "Developer office hours",
     ["Invite the engineering leads", "Share a review checklist", "Collect cases where the agent was wrong"]),
    ("provisioning", "Sign-on and seat setup done by hand", ("sign-on",), "Onboarding guide: automated seats",
     ["Send the setup guide", "Offer a setup session", "Confirm seats are created automatically"]),
]


def themes(accounts: list[dict]) -> list[dict]:
    out = []
    for key, title, words, asset, steps in THEMES:
        hit = [a for a in accounts if a["note"] and any(w in a["note"].lower() for w in words)]
        out.append({
            "key": key, "title": title, "asset": asset, "steps": steps, "accounts": [a["id"] for a in hit],
            "arr": sum(a["arr"] for a in hit), "quote": hit[0]["note"] if hit else None,
        })
    return sorted(out, key=lambda t: -t["arr"])
