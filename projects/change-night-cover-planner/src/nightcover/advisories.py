"""Reads the text of `dnf updateinfo info` and turns security advisories into changes with a due date."""
import re
from datetime import date, timedelta

from pydantic import BaseModel

from .models import Change, Week

DUE_DAYS = {"Critical": 15, "Important": 30, "Moderate": 90, "Low": 180}
PATCH_HOURS = 4
MAX_CHANGES = 14


class Advisory(BaseModel):
    id: str
    severity: str
    title: str
    package: str
    updated: date
    due: date
    cves: list[str] = []


def read(text: str) -> list[Advisory]:
    out = {}
    for m in re.finditer(r"(?m)^[ \t]*(?:\w+: )?(?P<title>[^\n=]+?)[ \t]*\n=+[ \t]*\n(?P<body>.*?)(?=^=+[ \t]*$|\Z)", text, re.DOTALL):
        body = m["body"]

        def get(key, body=body):
            found = re.search(rf"(?m)^\s*{key}\s*: (.+?)\s*$", body)
            return found[1] if found else ""
        id_, severity, day = get("Update ID"), get("Severity"), get("Updated")[:10]
        if get("Type") != "security" or severity not in DUE_DAYS or not id_:
            continue
        try:
            updated = date.fromisoformat(day)
        except ValueError:
            continue
        title = m["title"].strip()
        out[id_[:40]] = Advisory(id=id_[:40], severity=severity, title=title[:80], package=re.split(r"[ ,:]", title)[0][:60],
                                 updated=updated, due=updated + timedelta(days=DUE_DAYS[severity]),
                                 cves=re.findall(r"CVE-\d{4}-\d+", body)[:20])
    return list(out.values())


def merge(w: Week, found: list[Advisory]) -> tuple[Week, list[Advisory]]:
    """One patch change for each system, due when its earliest advisory is. Returns what fits no system as well."""
    w, rest = w.model_copy(deep=True), []
    for a in sorted(found, key=lambda a: a.due):
        systems = [s for s in w.systems if any(a.package.lower() == p.lower() for p in s.packages)]
        if not systems:
            rest.append(a)
        for s in systems:
            if any(c.system == s.id and a.id in c.why for c in w.changes):
                continue
            note = f"{a.id}, {a.severity.lower()}, {a.package}"
            own = next((c for c in w.changes if c.id == f"patch-{s.id}"), None)
            if own:
                own.due = min(own.due or a.due, a.due)
                if len(own.why) + len(note) < 290:
                    own.why += f"; {note}"
            elif len(w.changes) < MAX_CHANGES:
                w.changes.append(Change(id=f"patch-{s.id}", title=f"Patch {s.name}"[:80], system=s.id, hours=PATCH_HOURS,
                                        due=a.due, why=note))
            elif a not in rest:
                rest.append(a)
    return w, rest
