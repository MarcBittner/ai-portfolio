"""Invented ideas and meeting actions."""

from datetime import date, timedelta


def idea(title, source, theme, summary, v, m, i, measure, c, mk, p, s):
    return {"title": title, "source": source, "theme": theme, "summary": summary,
            "viability": v, "measurability": m, "impact": i, "measure": measure,
            "effort": {"curriculum": c, "marketing": mk, "product": p, "sales": s}}


IDEAS = [
    idea("Hands-on lab: attacking and defending AI agents", "Offensive research lead", "AI security",
         "A short lab where students break an agent's tool permissions and then fix them.",
         4, 5, 4, "300 lab completions in the first quarter", 9, 3, 4, 2),
    idea("Free incident playbook for small water utilities", "Industrial systems lead", "Community",
         "A plain checklist for teams with no security staff.",
         5, 3, 5, "50 utilities report they use it", 3, 4, 1, 1),
    idea("Annual survey on AI use in security teams", "Research director", "AI security",
         "Original research with a public report and a webcast.",
         4, 4, 4, "800 responses and 10 press mentions", 2, 7, 1, 2),
    idea("Post-quantum migration workshop", "Cryptography instructor", "Quantum",
         "One day on finding what to replace first.",
         3, 4, 3, "Two paid private sessions booked", 8, 3, 3, 3),
    idea("A summit on the future of everything AI", "Senior fellow", "Emerging trends",
         "A flagship event. The audience and the goal are still open.",
         3, 1, 4, "", 6, 12, 2, 6),
    idea("Weekly video on the newest model releases", "Marketing manager", "AI news",
         "Quick reactions every week.",
         4, 3, 1, "Views per episode", 2, 6, 0, 0),
]


def state(today: date) -> dict:
    def task(text, owner, days):
        return {"task": text, "owner": owner, "due": (today + timedelta(days=days)).isoformat(), "done": False}

    return {"ideas": IDEAS, "weights": {"viability": 4, "measurability": 3, "impact": 3}, "projects": [],
            "tasks": [task("Send the survey question draft for review", "Research director", -6),
                      task("Price the lab hosting for 300 students", "Product lead", -2),
                      task("Name a sales contact for utility partners", "Sales lead", 5),
                      task("List events where the playbook could be announced", "Marketing manager", 9)]}
