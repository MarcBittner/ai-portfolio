import os
import re
from dataclasses import dataclass
from pathlib import Path

SQL_DIR = Path(os.environ.get("RELEASES_DIR", Path(__file__).resolve().parents[2] / "deploy" / "releases"))


@dataclass(frozen=True)
class Release:
    id: str
    title: str
    summary: str
    owner_column: str
    job_format: str

    @property
    def sql(self) -> str:
        return (SQL_DIR / f"{self.id}.sql").read_text()


RELEASES = {
    r.id: r
    for r in [
        Release("2.1-add-priority", "2.1 Add run priority", "A new column with a default.", "owner", "flat"),
        Release("2.2-rename-owner", "2.2 Rename owner to team", "Renames a column and changes the job message.",
                "team", "nested"),
        Release("2.2-expand-owner", "2.2 Add team beside owner", "The same change, expand step only: both are written.",
                "both", "both"),
        Release("2.3-drop-review-notes", "2.3 Drop review notes", "Removes a column the team thinks is unused.",
                "owner", "flat"),
    ]
}

_RULES = [
    (r"^ALTER TABLE \w+ ADD COLUMN \w+ (?!.*NOT NULL(?!.*DEFAULT))", "compatible",
     "Adds a column. The old version does not ask for it."),
    (r"^UPDATE \w+ SET ", "compatible", "Backfills data the old version does not read."),
    (r"^ALTER TABLE \w+ RENAME ", "breaks-old-code", "Renames something the old version still asks for."),
    (r"^ALTER TABLE \w+ DROP ", "destroys-data", "Deletes stored data. Only a backup can bring it back."),
]


def statements(sql: str) -> list[str]:
    lines = [line for line in sql.splitlines() if not line.strip().startswith("--")]
    return [" ".join(s.split()) for s in "\n".join(lines).split(";") if s.strip()]


def classify(sql: str) -> list[dict]:
    out = []
    for stmt in statements(sql):
        for pattern, kind, why in _RULES:
            if re.match(pattern, stmt, re.IGNORECASE):
                break
        else:
            kind, why = "unknown", "Not a change this gate understands, so it is treated as unsafe."
        out.append({"sql": stmt, "kind": kind, "why": why})
    return out


def rollback_safe(sql: str) -> bool:
    return all(c["kind"] == "compatible" for c in classify(sql))


def plan(release: Release) -> dict:
    safe = rollback_safe(release.sql)
    steps = [
        f"aws rds create-db-snapshot --db-instance-identifier platform-db --db-snapshot-identifier pre-{release.id}"
        .replace(".", "-"),
        f"helm upgrade platform deploy/chart --set image.tag={release.id.split('-')[0]} --wait"
        + (" --atomic" if safe else ""),
    ]
    if safe:
        verdict = "helm rollback is enough"
        advice = "--atomic is safe here: an automatic rollback lands on a version that can still read the database."
    else:
        verdict = "helm rollback is NOT enough"
        advice = ("No --atomic: Helm would put the old pods back without undoing the migration. "
                  "Fix forward, or restore the snapshot and replay the writes accepted since.")
    return {"changes": classify(release.sql), "safe": safe, "verdict": verdict, "advice": advice, "commands": steps}
