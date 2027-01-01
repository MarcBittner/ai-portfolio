"""Reads the two exports (Jira issues, ServiceNow change requests) and the client settings."""

import csv
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

SAMPLE = Path(__file__).parent / "sample"
SEVERE = {"Highest", "High"}


@dataclass(frozen=True)
class Client:
    name: str
    weekday: int
    start_hour: int
    end_hour: int
    nth: int | None = None
    month_end_freeze: bool = False
    freezes: tuple = ()


@dataclass(frozen=True)
class Release:
    key: str
    name: str
    team: str
    client: str
    ready: date
    system_days: int
    acceptance_days: int
    old_date: date
    contract: date
    waits_for: tuple = ()
    test_started: date | None = None
    test_finished: date | None = None
    accepted: date | None = None
    went_live: date | None = None
    shared: bool = False
    change: str = ""
    cab_required: bool = True
    approval: str = "not requested"
    backout_plan: str = ""
    install_hours: float = 0
    check_hours: float = 0
    backout_hours: float = 0
    rehearsed: date | None = None
    backout_owner: str = ""
    defects: tuple = field(default=())

    @property
    def test_days(self):
        return self.system_days + self.acceptance_days


@dataclass(frozen=True)
class Calendar:
    today: date
    holidays: frozenset
    clients: dict
    releases: tuple
    shared_change: str = "shared change"

    def release(self, key):
        return next(r for r in self.releases if r.key == key)

    def late(self, weeks):
        """The same calendar with the release that carries the shared change ready `weeks` later."""
        from dataclasses import replace

        return replace(self, releases=tuple(
            replace(r, ready=r.ready + timedelta(weeks=weeks)) if r.shared and not r.test_started else r
            for r in self.releases))


def _jira_date(text):
    return datetime.strptime(text, "%d/%b/%y").date() if text else None


def _rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load(folder=SAMPLE):
    folder = Path(folder)
    settings = json.loads((folder / "settings.json").read_text())
    clients = {
        name: Client(name=name, weekday=c["weekday"], nth=c["nth"], start_hour=c["start_hour"],
                     end_hour=c["end_hour"], month_end_freeze=c["month_end_freeze"],
                     freezes=tuple((date.fromisoformat(a), date.fromisoformat(b)) for a, b in c["freezes"]))
        for name, c in settings["clients"].items()
    }
    issues = _rows(folder / "jira_releases.csv")
    changes = {row["u_jira_key"]: row for row in _rows(folder / "change_request.csv")}
    releases = []
    for row in issues:
        if row["Issue Type"] != "Release":
            continue
        change = changes[row["Issue key"]]

        def custom(name, row=row):
            return row[f"Custom field ({name})"]

        releases.append(Release(
            key=row["Issue key"], name=row["Summary"], team=custom("Team"), client=custom("Client"),
            ready=_jira_date(custom("Ready for test")), system_days=int(custom("System test days")),
            acceptance_days=int(custom("Acceptance days")),
            old_date=datetime.fromisoformat(change["start_date"]).date(), contract=_jira_date(custom("Contract date")),
            waits_for=tuple(k.strip() for k in row["Inward issue link (Blocks)"].split(";") if k.strip()),
            test_started=_jira_date(custom("Test started")), test_finished=_jira_date(custom("Test finished")),
            accepted=_jira_date(custom("Client accepted")), went_live=_jira_date(custom("Went live")),
            shared=custom("Carries shared change") == "yes", change=change["number"],
            cab_required=change["cab_required"] == "true", approval=change["approval"],
            backout_plan=change["backout_plan"], install_hours=float(change["u_install_hours"]),
            check_hours=float(change["u_check_hours"]), backout_hours=float(change["u_backout_hours"]),
            rehearsed=date.fromisoformat(change["u_backout_rehearsed_on"]) if change["u_backout_rehearsed_on"] else None,
            backout_owner=change["u_backout_owner"],
            defects=tuple((d["Issue key"], d["Priority"], d["Status"]) for d in issues
                          if d["Issue Type"] == "Bug" and d["Fix Version/s"] == row["Fix Version/s"]),
        ))
    return Calendar(today=date.fromisoformat(settings["today"]),
                    holidays=frozenset(date.fromisoformat(d) for d in settings["holidays"]),
                    clients=clients, releases=tuple(releases), shared_change=settings["shared_change"])
