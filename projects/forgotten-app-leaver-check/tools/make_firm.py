"""Make a made-up firm: its files, and the right answer for every account.

    python tools/make_firm.py a   # writes src/leavercheck/data and tools/answers_a.json
    python tools/make_firm.py b   # writes tools/firm_b and tools/answers_b.json

The answers are written here, from what was planted, and never read by the app.
"""

import csv
import io
import json
import random
import shutil
import sys
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import cases

ROOT = Path(__file__).resolve().parent.parent
ZONES = {"Denver": "America/Denver", "Calgary": "America/Edmonton", "Pune": "Asia/Kolkata"}
DOMAIN = "example.com"
TODAY = date(2027, 1, 4)

FIRST = {
    "Denver": ["Avery", "Blake", "Casey", "Devon", "Elliot", "Frances", "Gideon", "Harper", "Isla", "Jules", "Keaton", "Logan", "Marlow", "Noor", "Owen", "Paige", "Quinn", "Reese", "Sawyer", "Tatum", "Uma", "Vance", "Wren", "Yael", "Zane", "Nadia", "Theo", "Imani", "Rafael", "Celeste"],
    "Calgary": ["Amelie", "Brooks", "Corin", "Delphine", "Emmett", "Fiona", "Grady", "Hollis", "Ines", "Jasper", "Keira", "Lachlan", "Maeve", "Nolan", "Odette", "Perrin", "Rowan", "Sabine", "Tobias", "Willa", "Anouk", "Bastien", "Clementine", "Dashiell"],
    "Pune": ["Aarav", "Aditi", "Akash", "Anjali", "Deepa", "Farhan", "Gauri", "Harsh", "Isha", "Kabir", "Kavya", "Manish", "Meera", "Nikhil", "Pooja", "Rahul", "Sameer", "Sneha", "Tanvi", "Varun", "Yash", "Neha", "Omkar", "Ritu", "Siddharth"],
}
LAST = {
    "Denver": ["Alder", "Bancroft", "Castellan", "Dunmore", "Ellery", "Fairbanks", "Garrick", "Hollister", "Ingram", "Jessup", "Kessler", "Lockhart", "Merritt", "Norwood", "Ostrander", "Pemberton", "Quimby", "Redfern", "Stanhope", "Thorne", "Underhill", "Varga", "Whitlock"],
    "Calgary": ["Aubert", "Beaulieu", "Corriveau", "Deschamps", "Ferland", "Gauthier", "Halvorsen", "Jankowski", "Kowalchuk", "Lemieux", "MacAulay", "Nystrom", "Olafson", "Pruden", "Rasmussen", "Sandhu", "Tremblay", "Vachon", "Wozniak"],
    "Pune": ["Apte", "Bhosale", "Chavan", "Deshpande", "Gokhale", "Jadhav", "Joshi", "Kale", "Kulkarni", "Mane", "Nene", "Pawar", "Phadke", "Ranade", "Sathe", "Shinde", "Tambe", "Wagh"],
}

# name, style of its user list, share of all staff with an account, monthly price or None, seats
APPS = {
    "Google Workspace": ("google", 1.0, 14.40, "monthly"),
    "Huddleline": ("a", 1.0, 8.75, "monthly"),
    "Rosterly": ("b", 1.0, 6.00, "monthly"),
    "Keyhollow": ("c", 0.65, 7.99, "monthly"),
    "Pagecairn": ("a", 0.45, 5.75, "monthly"),
    "Spendnest": ("b", 0.35, 9.00, "monthly"),
    "Sprintpin": ("c", 0.30, 10.00, "monthly"),
    "Vidrooms": ("a", 0.30, 13.33, "monthly"),
    "Forgeyard": ("c", 0.30, 21.00, "monthly"),
    "Helpharbor": ("scim", 0.14, 49.00, "monthly"),
    "Nimbusgate": ("b", 0.14, None, None),
    "Leadloom": ("a", 0.12, 75.00, "monthly"),
    "Pollsnap": ("a", 0.09, None, None),
    "Slotpick": ("b", 0.10, 12.00, "monthly"),
    "Sketchwire": ("c", 0.10, 10.00, "monthly"),
    "Mailsprout": ("a", 0.05, 20.00, "monthly"),
    "Formhopper": ("b", 0.04, None, None),
    "Transcribly": ("a", 0.05, None, None),
    "Design Board": ("c", 0.12, 15.00, "monthly"),
    "Signflow": ("names", 0.08, 25.00, "monthly"),
    "Chartdeck": ("b", 0.06, 300.00, "yearly"),
    "Screenreel": ("a", 0.07, 12.50, "monthly"),
    "Seat Planner": ("b", 0.05, 4.00, "monthly"),
    "Vaultling": ("a", 0.04, 30.00, "monthly"),
    "Testlab": ("a", 0.50, 11.00, "monthly"),
    "Uplight": ("b", 0.06, 18.00, "monthly"),
}
SSO = list(APPS)[:12]
IN_GOOGLE_LOG = {
    "Pollsnap": "PollSnap", "Slotpick": "Slotpick Scheduler", "Sketchwire": "Sketchwire Whiteboard",
    "Mailsprout": "Mailsprout", "Formhopper": "Formhopper Forms", "Transcribly": "Transcribly Notetaker",
}
CARD_TEXT = {
    "Huddleline": "HUDDLELINE.COM BUSINESS", "Rosterly": "ROSTERLY INC", "Keyhollow": "KEYHOLLOW TEAMS",
    "Pagecairn": "PAGECAIRN*CLOUD", "Spendnest": "SPENDNEST SUBSCRIPTION", "Sprintpin": "SPRINTPIN SOFTWARE",
    "Vidrooms": "VIDROOMS.US", "Forgeyard": "FORGEYARD* ORG", "Helpharbor": "HELPHARBOR HQ",
    "Leadloom": "LEADLOOM CRM", "Google Workspace": "GOOGLE *GSUITE", "Slotpick": "SLOTPICK.IO",
    "Sketchwire": "SKETCHWIRE LTD", "Mailsprout": "MSPROUT* EMAIL", "Design Board": "DSGNBRD* TEAM 4415",
    "Signflow": "SGNFLW E-SIGN", "Chartdeck": "CHARTDECK ANNUAL PLAN", "Screenreel": "SCRNREEL.COM",
    "Seat Planner": "SEATPLANNER APP", "Vaultling": "NORTHGATE RESELL*VLTLG BKP", "Testlab": "TESTLAB CI RUNNERS",
    "Uplight": "UPLIGHT MONITORING",
}
HOLDERS = ["Rosa Delgado", "Ben Thackeray", "Priya Raghavan", "Martin Oyelaran", "Helen Strand", "Sanjay Kelkar"]


def utc(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def local(day: date, hour: int, minute: int, office: str) -> datetime:
    return datetime.combine(day, time(hour, minute), ZoneInfo(ZONES[office]))


def address(first: str, last: str) -> str:
    return f"{first}.{last}@{DOMAIN}".lower()


class Firm:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.people: list[dict] = []
        self.accounts: dict[str, list[dict]] = {app: [] for app in APPS}
        self.ticks: list[dict] = []
        self.jobs: list[dict] = []
        self.shared: list[tuple[str, str]] = []
        self.number = 1000
        self.used: set[str] = set()

    def person(self, first, last, office, **extra) -> dict:
        self.number += 1
        work = address(first, last)
        while work in self.used and "work" not in extra:
            work = work.replace("@", f"{self.rng.randint(2, 9)}@")
        row = {
            "id": len(self.people), "number": f"E{self.number}", "first": first, "last": last, "office": office,
            "work": extra.pop("work", work), "former": "", "other": "",
            "personal": f"{first}.{last}{self.rng.randint(10, 99)}@mail.example".lower(),
            "type": "employee", "start": date(2023, 1, 9) + timedelta(days=self.rng.randint(0, 900)),
            "last_day": None, "told": None,
        }
        row.update(extra)
        self.used.add(row["work"])
        self.people.append(row)
        return row

    def leaver(self, first, last, office, last_day, **extra) -> dict:
        told = extra.pop("told", utc(local(last_day - timedelta(days=9), 10, 0, office)))
        return self.person(first, last, office, last_day=last_day, told=told, **extra)

    def account(self, app, person, *, state="closed", closed=None, truth=None, **extra) -> dict:
        """One row of an app's user list. truth: leaver, working, nobody."""
        row = {
            "email": person["work"] if person else "", "name": f"{person['first']} {person['last']}" if person else "",
            "number": person["number"] if person and APPS[app][0] in ("c", "google", "scim") else "",
            "state": state, "closed": closed, "seen": None, "person": person["id"] if person else None,
            "truth": truth or ("leaver" if person and person["last_day"] else "working" if person else "nobody"),
        }
        row.update(extra)
        if row["seen"] is None:
            end = person["last_day"] if person and row["truth"] == "leaver" else date(2027, 1, 2)
            office = person["office"] if person else "Denver"
            row["seen"] = utc(local(end - timedelta(days=self.rng.randint(0, 6)), self.rng.randint(8, 16),
                                    self.rng.randint(0, 59), office))
        self.accounts[app].append(row)
        return row

    def normal_close(self, person, app) -> datetime:
        return local(person["last_day"], self.rng.choice([16, 17, 18]), self.rng.randint(0, 59), person["office"])

    def leaver_apps(self, person, apps, **kwargs) -> None:
        """Accounts closed the same day, as the steps should do it."""
        for app in apps:
            self.account(app, person, state="closed", closed=utc(self.normal_close(person, app)), **kwargs)

    def background(self, count: int, testlab_total: int) -> None:
        taken = {(p["first"], p["last"]) for p in self.people}
        offices = ["Denver"] * 9 + ["Calgary"] * 5 + ["Pune"] * 11
        while sum(1 for p in self.people if not p["last_day"]) < count:
            office = self.rng.choice(offices)
            first, last = self.rng.choice(FIRST[office]), self.rng.choice(LAST[office])
            if (first, last) in taken:
                continue
            taken.add((first, last))
            self.person(first, last, office)
        working = [p for p in self.people if not p["last_day"] and p["type"] == "employee"]
        for app, (_, share, _, _) in APPS.items():
            have = {a["person"] for a in self.accounts[app]}
            wanted = testlab_total if app == "Testlab" else round(share * len(working))
            pool = [p for p in working if p["id"] not in have]
            wanted = max(0, wanted - (len(self.accounts[app]) if app == "Testlab" else 0))
            for person in self.rng.sample(pool, min(wanted, len(pool))):
                self.account(app, person, state="active")


HEADERS = {
    "a": ["email", "name", "status", "last_login", "deactivated_at"],
    "b": ["Email Address", "Full Name", "Active", "Last Seen", "Removed On"],
    "c": ["login", "display_name", "staff_id", "state", "last_seen_utc", "disabled_at"],
    "names": ["Signer name", "Access", "Last signed in", "Access removed at"],
}


def table(rows: list[list]) -> str:
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def line(style: str, a: dict) -> list:
    active = a["state"] == "active"
    closed = a["closed"] or ""
    if style == "a":
        return [a["email"], a["name"], "active" if active else "deactivated", a["seen"], closed]
    if style == "b":
        return [a["email"], a["name"], "Yes" if active else "No", a["seen"], closed]
    if style == "c":
        return [a["email"], a["name"], a["number"], "active" if active else "disabled", a["seen"], closed]
    return [a["name"], "enabled" if active else "removed", a["seen"], closed]


def write(firm: Firm, data: Path, setup: dict) -> dict:
    shutil.rmtree(data, ignore_errors=True)
    for sub in ("hr", "it", "signin", "google", "finance", "exports"):
        (data / sub).mkdir(parents=True)
    people = sorted(firm.people, key=lambda p: p["number"])
    (data / "hr/people.csv").write_text(table(
        [["employee_number", "first_name", "last_name", "office", "worker_type", "work_email", "former_work_emails",
          "other_work_emails", "personal_email", "start_date", "last_day", "it_told_at"]]
        + [[p["number"], p["first"], p["last"], p["office"], p["type"], p["work"], p["former"], p["other"],
            p["personal"], p["start"], p["last_day"] or "", p["told"] or ""] for p in people]))
    (data / "hr/shared_mailboxes.csv").write_text(table([["address", "used_for"]] + [list(s) for s in firm.shared]))
    (data / "it/leaver_steps.csv").write_text(table(
        [["employee_number", "app", "ticked_at"]] + [[t["number"], t["app"], t["at"]] for t in firm.ticks]))
    (data / "it/scheduled_jobs.csv").write_text(table(
        [["app", "account", "job", "schedule", "last_run"]]
        + [[j["app"], j["account"], j["job"], j["schedule"], j["last_run"]] for j in firm.jobs]))

    owners = {app: HOLDERS[i % len(HOLDERS)] for i, app in enumerate(APPS)}
    (data / "signin/apps.csv").write_text(table([["app", "owner"]] + [[app, owners[app]] for app in SSO]))

    users, admin = [], []
    for a in sorted(firm.accounts["Google Workspace"], key=lambda a: a["email"]):
        person = firm.people[a["person"]] if a["person"] is not None else None
        user = {
            "kind": "admin#directory#user", "primaryEmail": a["email"],
            "name": {"fullName": a["name"]}, "suspended": a["state"] != "active", "archived": False,
            "lastLoginTime": a["seen"].replace("Z", ".000Z"),
        }
        if a.get("aliases"):
            user["aliases"] = a["aliases"]
        if person:
            user["externalIds"] = [{"type": "organization", "value": person["number"]}]
        users.append(user)
        if a["closed"]:
            admin.append({"id": {"time": a["closed"], "applicationName": "admin"}, "events": [
                {"name": "SUSPEND_USER", "parameters": [{"name": "USER_EMAIL", "value": a["email"]}]}]})
    (data / "google/users.json").write_text(json.dumps({"kind": "admin#directory#users", "users": users}, indent=1))
    (data / "google/admin_log.json").write_text(json.dumps(
        {"kind": "admin#reports#activities", "items": sorted(admin, key=lambda i: i["id"]["time"])}, indent=1))

    events = []
    for app, shown in IN_GOOGLE_LOG.items():
        rows = [a for a in firm.accounts[app] if a["email"].endswith("@" + DOMAIN)]
        for a in firm.rng.sample(rows, max(1, len(rows) * 2 // 3)) if rows else []:
            stamp = local(date(2026, 1, 1) + timedelta(days=firm.rng.randint(0, 270)), 11, firm.rng.randint(0, 59),
                          "Denver")
            events.append({"id": {"time": utc(stamp), "applicationName": "token"}, "actor": {"email": a["email"]},
                           "events": [{"name": "authorize", "parameters": [
                               {"name": "app_name", "value": shown},
                               {"name": "client_id", "value": f"{1000 + len(shown)}.apps.{app[:4].lower()}.example"}]}]})
    (data / "google/token_log.json").write_text(json.dumps(
        {"kind": "admin#reports#activities", "items": sorted(events, key=lambda e: e["id"]["time"])}, indent=1))

    charges = []
    for app, text in CARD_TEXT.items():
        _, _, price, plan = APPS[app]
        text = setup.get("card_text", {}).get(app, text)
        if price is None:
            continue
        seats = max(1, len(firm.accounts[app]))
        holder = owners[app]
        if plan == "yearly":
            charges.append([date(2026, 2, 11), holder, text, f"{price * seats:.2f}", f"{seats} seats, yearly"])
        else:
            for month in range(1, 13):
                charges.append([date(2026, month, 3 + len(app) % 20), holder, text, f"{price * seats:.2f}",
                                f"{seats} seats, monthly"])
    for day, text, amount in setup["other_charges"]:
        charges.append([day, firm.rng.choice(HOLDERS), text, amount, ""])
    charges.sort(key=lambda c: (c[0], c[2]))
    (data / "finance/card_statement.csv").write_text(table(
        [["date", "card_holder", "description", "amount_usd", "memo"]] + charges))

    answers = []
    index = [["app", "file", "exported_at", "users_in_app"]]
    for app, (style, *_rest) in APPS.items():
        rows = sorted(firm.accounts[app], key=lambda a: (a["email"], a["name"]))
        total = len(rows)
        if app in setup["no_list"]:
            shown: list = []
        else:
            shown = rows[:100] if app in setup["cut_off"] else rows
        exported = setup["stale"].get(app, "2027-01-03T15:00:00Z")
        slug = app.lower().replace(" ", "-")
        name = "google/users.json" if style == "google" else f"exports/{slug}.{'json' if style == 'scim' else 'csv'}"
        if app not in setup["no_list"]:
            index.append([app, name, exported, total])
            if style == "scim":
                (data / name).write_text(json.dumps({
                    "schemas": ["urn:ietf:params:scim:api:messages:2.0:ListResponse"], "totalResults": total,
                    "Resources": [{
                        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"], "userName": a["email"],
                        "externalId": a["number"], "displayName": a["name"], "active": a["state"] == "active",
                        "meta": {"resourceType": "User", "lastModified": a["closed"] or a["seen"]},
                    } for a in shown]}, indent=1))
            elif style != "google":
                (data / name).write_text(table([HEADERS[style]] + [line(style, a) for a in shown]))
        for row_number, a in enumerate(rows, start=1):
            if a["truth"] == "working":
                continue
            answers.append({
                "app": app, "account": a["email"] or a["name"], "row": row_number, "truth": a["truth"],
                "result": a.get("result", "same day"), "case": a.get("case", ""),
            })
    (data / "exports/index.csv").write_text(table(index))
    total = sum(len(v) for v in firm.accounts.values())
    return {"accounts": total, "leaver_accounts": answers}


def main(which: str) -> None:
    setup = cases.SETUP[which]
    firm = Firm(setup["seed"])
    setup["plant"](firm, sys.modules[__name__])
    firm.background(setup["working"], setup["testlab_users"])
    data = ROOT / ("src/leavercheck/data" if which == "a" else f"tools/firm_{which}")
    answers = write(firm, data, setup)
    (ROOT / f"tools/answers_{which}.json").write_text(json.dumps(answers, indent=1) + "\n")
    print(which, "accounts:", answers["accounts"], "people:", len(firm.people))


if __name__ == "__main__":
    main(sys.argv[1])
