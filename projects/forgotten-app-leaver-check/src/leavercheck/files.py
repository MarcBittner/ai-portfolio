"""Read the folder of made-up files. Each app writes its list with its own headings."""

import csv
import hashlib
import io
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

DATA = Path(__file__).parent / "data"

HEADINGS = {
    "email": ("email", "Email Address", "login"),
    "name": ("name", "Full Name", "display_name", "Signer name"),
    "number": ("staff_id",),
    "state": ("status", "Active", "state", "Access"),
    "seen": ("last_login", "Last Seen", "last_seen_utc", "Last signed in"),
    "closed_at": ("deactivated_at", "Removed On", "disabled_at", "Access removed at"),
}
ACTIVE = {"active", "yes", "enabled"}


def stamp(text: str) -> datetime | None:
    return datetime.fromisoformat(text.replace("Z", "+00:00")) if text else None


@dataclass
class AppList:
    file: str
    sha256: str
    exported_at: datetime
    users_in_app: int
    rows: list[dict]


@dataclass
class Bundle:
    people: list[dict]
    shared: set[str]
    ticks: dict[tuple[str, str], datetime]
    jobs: list[dict]
    signin: list[dict]
    google_users: list[dict]
    token_events: list[dict]
    charges: list[dict]
    lists: dict[str, AppList] = field(default_factory=dict)


def table(path: Path) -> list[dict]:
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))


def _pick(row: dict, what: str) -> str:
    return next((row[h] for h in HEADINGS[what] if h in row), "").strip()


def _csv_rows(path: Path) -> list[dict]:
    return [
        {
            "email": _pick(r, "email").lower(), "name": _pick(r, "name"), "number": _pick(r, "number"),
            "active": _pick(r, "state").lower() in ACTIVE, "seen": stamp(_pick(r, "seen")),
            "closed_at": stamp(_pick(r, "closed_at")), "aliases": [],
        }
        for r in table(path)
    ]


def _scim_rows(path: Path) -> list[dict]:
    # meta.lastModified says when the record last changed, so it is not taken as a closing time.
    return [
        {
            "email": r["userName"].lower(), "name": r.get("displayName", ""), "number": r.get("externalId", ""),
            "active": r["active"], "seen": None, "closed_at": None, "aliases": [],
        }
        for r in json.loads(path.read_text(encoding="utf-8"))["Resources"]
    ]


def _google_rows(users: list[dict], suspended_at: dict[str, datetime]) -> list[dict]:
    rows = []
    for user in users:
        email = user["primaryEmail"].lower()
        active = not (user.get("suspended") or user.get("archived"))
        number = next((x["value"] for x in user.get("externalIds", []) if x.get("type") == "organization"), "")
        rows.append({
            "email": email, "name": user.get("name", {}).get("fullName", ""), "number": number, "active": active,
            "seen": stamp(user.get("lastLoginTime", "")), "closed_at": None if active else suspended_at.get(email),
            "aliases": [a.lower() for a in user.get("aliases", [])],
        })
    return rows


def _param(event: dict, name: str) -> str:
    return next((p.get("value", "") for p in event.get("parameters", []) if p["name"] == name), "")


def load(folder: Path) -> Bundle:
    users = json.loads((folder / "google/users.json").read_text(encoding="utf-8"))["users"]
    admin = json.loads((folder / "google/admin_log.json").read_text(encoding="utf-8"))["items"]
    suspended_at = {
        _param(e, "USER_EMAIL").lower(): stamp(item["id"]["time"])
        for item in admin for e in item["events"] if e["name"] == "SUSPEND_USER"
    }
    tokens = json.loads((folder / "google/token_log.json").read_text(encoding="utf-8"))["items"]
    people = table(folder / "hr/people.csv")
    for p in people:
        p["last_day"] = date.fromisoformat(p["last_day"]) if p["last_day"] else None
        p["start_date"] = date.fromisoformat(p["start_date"])
        p["it_told_at"] = stamp(p["it_told_at"])
    bundle = Bundle(
        people=people,
        shared={r["address"].lower() for r in table(folder / "hr/shared_mailboxes.csv")},
        ticks={(r["employee_number"], r["app"]): stamp(r["ticked_at"]) for r in table(folder / "it/leaver_steps.csv")},
        jobs=table(folder / "it/scheduled_jobs.csv"),
        signin=table(folder / "signin/apps.csv"),
        google_users=users,
        token_events=[
            {"time": stamp(item["id"]["time"]), "email": item["actor"]["email"].lower(),
             "app_name": _param(e, "app_name")}
            for item in tokens for e in item["events"] if e["name"] == "authorize"
        ],
        charges=[{**r, "date": date.fromisoformat(r["date"])} for r in table(folder / "finance/card_statement.csv")],
    )
    for entry in table(folder / "exports/index.csv"):
        path = folder / entry["file"]
        if entry["file"] == "google/users.json":
            rows = _google_rows(users, suspended_at)
        else:
            rows = _scim_rows(path) if path.suffix == ".json" else _csv_rows(path)
        for number, row in enumerate(rows, start=1):
            row["row"] = number
        bundle.lists[entry["app"]] = AppList(
            file=entry["file"], sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            exported_at=stamp(entry["exported_at"]), users_in_app=int(entry["users_in_app"]), rows=rows,
        )
    return bundle
