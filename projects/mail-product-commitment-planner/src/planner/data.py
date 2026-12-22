"""Invented sample quarter."""

WEEKS = 13
PEOPLE = ["Ines", "Tomas", "Priya", "Wren", "Olu", "Matteo", "Hana"]
AI_CHECKS = {
    "privacy": "Mail stays on the device, or the user opted in",
    "security": "Hostile message text tested",
    "cost": "Cost per month estimated",
    "oversight": "A person reviews before anything is sent",
}


def team(key, name, engineers, unplanned, last):
    return {"id": key, "name": name, "engineers": engineers, "unplanned": unplanned, "last_unplanned": last}


def item(key, team_id, title, kind, effort, due, owner, support="", needs=(), checks=None):
    return {"id": key, "team": team_id, "title": title, "kind": kind, "effort": effort, "due": due,
            "owner": owner, "support": support, "needs": list(needs), "checks": checks, "deferred": False}


def sample():
    return {
        "teams": [
            team("desktop", "Desktop app", 8, 35, 34),
            team("mobile", "Mobile app", 5, 30, 31),
            team("hosted", "Hosted services", 6, 40, 38),
            team("ai", "AI features", 3, 20, 18),
            team("internal", "Internal tools and IT", 3, 50, 52),
        ],
        # List order is priority order within each team.
        "items": [
            item("storage", "hosted", "Storage move for hosted mail", "Technical health", 22, 8, "Priya"),
            item("sso", "hosted", "Single sign-on for enterprise customers", "Partner promise", 14, 9, "Tomas"),
            item("restore", "hosted", "Backup restore drill", "Reliability", 6, 13, "Priya"),
            item("release", "desktop", "Yearly desktop release", "Release", 36, 9, "Ines"),
            item("reader", "desktop", "Screen reader fixes in the message list", "Accessibility", 12, 11, "Wren"),
            item("policy", "desktop", "Enterprise policy controls", "Partner promise", 14, 12, "Ines", "Olu", ["sso"]),
            item("calendar", "mobile", "Mobile calendar beta", "Release", 30, 10, "Matteo"),
            item("push", "mobile", "Push notifications for paid accounts", "Paid service", 12, 13, "", "Olu", ["storage"]),
            item("summaries", "ai", "On-device message summaries", "AI feature", 16, 10, "Hana",
                 checks={"privacy": True, "security": True, "cost": False, "oversight": True}),
            item("access", "internal", "Staff access review and offboarding", "Internal IT", 10, 8, "Olu"),
        ],
    }
