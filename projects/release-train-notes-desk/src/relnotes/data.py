from datetime import date, timedelta


def feature(fid, title, kind, team, release, note, *, days=0, done=(), needs=(), blocker=None):
    return {"id": fid, "title": title, "kind": kind, "team": team, "release": release, "note": note,
            "build_days": days, "checks": list(done), "needs": list(needs), "blocker": blocker}


def tuesday_from(day: date) -> date:
    return day + timedelta(days=(1 - day.weekday()) % 7)


def sample(today: date):
    every = ("tests", "ux", "rollback", "note")
    return {
        "releases": [
            {"id": "27.1", "name": "Portal release 27.1", "ship": tuesday_from(today + timedelta(days=11)), "published": None},
            {"id": "27.2", "name": "Portal release 27.2", "ship": tuesday_from(today + timedelta(days=25)), "published": None},
        ],
        "features": [
            feature("HUB-101", "Single sign-on for client workspaces", "New", "Identity", "27.1",
                    "Sign in to a client workspace with your company account.", done=every),
            feature("HUB-104", "Usage dashboard filters", "Improved", "Insights", "27.1",
                    "Filter the usage dashboard by team and by month.", done=("tests", "rollback", "note")),
            feature("HUB-107", "Automated account provisioning", "New", "Platform", "27.1",
                    "New cloud accounts are set up from an approved request.", days=12,
                    blocker={"text": "Waiting on the identity interface", "owner": "Identity team lead", "days": 4}),
            feature("HUB-109", "Audit log export", "New", "Platform", "27.1",
                    "Download the audit log of a new account as a file.", done=("tests", "ux", "note"),
                    needs=("HUB-107",)),
            feature("HUB-112", "Scheduled reports sent twice", "Fixed", "Insights", "27.1",
                    "Scheduled reports now arrive once.", done=every),
            feature("HUB-115", "Cost alerts by project", "New", "Insights", "27.2",
                    "Get an alert when a project passes its monthly budget.", days=8),
            feature("HUB-118", "Faster workspace search", "Improved", "Platform", "27.2",
                    "Search results in large workspaces load faster.", days=3),
        ],
    }
