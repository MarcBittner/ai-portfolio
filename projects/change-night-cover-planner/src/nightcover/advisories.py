"""Reads the text of `dnf updateinfo info` and turns security advisories into changes with a due date."""
import re
from datetime import date, timedelta

from pydantic import BaseModel

from .models import WHY, Change, Week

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
    # A title stands between two lines of "=", the fields of the advisory follow
    blocks, title, last = [], "", ""
    for line in (x.strip() for x in text.splitlines()):
        if line and not line.strip("="):
            if last:
                blocks.append((last, {}, []))
        elif blocks:
            key, _, value = line.partition(":")
            blocks[-1][1].setdefault(key.strip(), value.strip())
            blocks[-1][2].append(line)
        last = "" if line and not line.strip("=") else line or last
    for title, fields, lines in blocks:
        id_, severity, day = (fields.get(k, "") for k in ("Update ID", "Severity", "Updated"))
        day = day[:10]
        if fields.get("Type") != "security" or severity not in DUE_DAYS or not id_:
            continue
        try:
            updated = date.fromisoformat(day)
        except ValueError:
            continue
        title = re.sub(r"^\w+: ", "", title)
        out[id_[:40]] = Advisory(id=id_[:40], severity=severity, title=title[:80], package=re.split(r"[ ,:]", title)[0][:60],
                                 updated=updated, due=updated + timedelta(days=DUE_DAYS[severity]),
                                 cves=re.findall(r"CVE-\d{4}-\d+", "\n".join(lines))[:20])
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
                if len(own.why) + len(note) + 2 <= WHY:
                    own.why += f"; {note}"
                    own.due = min(own.due or a.due, a.due)
                elif a not in rest:
                    rest.append(a)
            elif len(w.changes) < MAX_CHANGES:
                w.changes.append(Change(id=f"patch-{s.id}", title=f"Patch {s.name}"[:80], system=s.id, hours=PATCH_HOURS,
                                        due=a.due, why=note))
            elif a not in rest:
                rest.append(a)
    return w, rest
