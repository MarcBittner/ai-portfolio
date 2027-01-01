"""Every leaver against every app, also where nothing was found. The same input gives the same file."""

import csv
import io

from .files import Bundle
from .timing import local

COLUMNS = ["person", "office", "time_zone", "last_day", "app", "result", "account", "matched_by",
           "closed_local", "closed_utc", "against_midnight", "source_file", "file_date", "row", "file_sha256",
           "closing_time_from", "reason_not_checked"]


def safe(value) -> str:
    """A spreadsheet would run a cell that starts like a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _hours(hours: float | None) -> str:
    if hours is None:
        return ""
    return f"{abs(hours):.2f} hours {'after' if hours > 0 else 'before'} midnight"


def to_csv(bundle: Bundle, result: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    reasons = {n["app"]: n["reason"] for n in result["not_checked"]}
    for person in sorted(result["people"], key=lambda p: p["name"]):
        head = [person["name"], person["office"], person["zone"], person["last_day"]]
        for app in sorted(result["apps"]):
            listed = bundle.lists.get(app)
            source = [listed.file, listed.exported_at.isoformat()] if listed else ["", ""]
            digest = listed.sha256 if listed else ""
            if app in reasons:
                rows = [[app, "not checked", "", "", "", "", "", *source, "", digest, "", reasons[app]]]
            else:
                mine = [f for f in person["findings"] if f["app"] == app]
                rows = [[app, "no account found", "", "", "", "", "", *source, "", digest, "", ""]] if not mine else []
                for f in sorted(mine, key=lambda f: f["row"]):
                    closed = f["closed_utc"]
                    proof = "google/admin_log.json" if closed and f["file"] == "google/users.json" else ""
                    rows.append([
                        app, "ask a person" if f["result"] == "ask" else f["result"], f["account"], f["matched_by"],
                        local(closed, person["office"]).strftime("%Y-%m-%d %H:%M") if closed else "",
                        closed.strftime("%Y-%m-%dT%H:%M:%SZ") if closed else "", _hours(f["hours"]), *source,
                        f["row"], digest, proof, "",
                    ])
            for row in rows:
                writer.writerow([safe(v) for v in head + row])
    return out.getvalue()
