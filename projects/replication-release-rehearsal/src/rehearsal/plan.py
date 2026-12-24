"""Puts a fix into the files of the plan, and writes the runbook from those files."""

import io
import json
import re
import zipfile
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from . import sample
from .files import Endpoint, Mappings, Plan, Settings, read
from .sqlguard import Refused

Line = Annotated[str, Field(max_length=4000)]
Name = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")]


class Patch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    before: list[Line] = Field(default=[], max_length=20)
    after: list[Line] = Field(default=[], max_length=20)
    source: list[Line] = Field(default=[], max_length=20)
    reload: list[Name] = Field(default=[], max_length=10)
    include: Name | None = None
    lob: int | None = Field(default=None, ge=1, le=102400)
    boolean: bool = False
    key: Name | None = None


def patched(p: Plan, change: Patch) -> Plan:
    new = p.model_copy(deep=True)
    new.before_sql = _add(p.before_sql, change.before)
    new.after_sql = _add(p.after_sql, change.after)
    new.source_fix = _add(p.source_fix, change.source)
    new.reload = list(dict.fromkeys([*p.reload, *change.reload]))
    if len(new.reload) > 10:
        raise Refused("One reload takes up to 10 tables.")
    if change.include:
        read(Mappings, p.mappings, "table-mappings.json")
        data = json.loads(p.mappings)
        if not Mappings.model_validate(data).selects(change.include):
            n = max([int(r["rule-id"]) for r in data["rules"] if str(r["rule-id"]).isdigit()], default=0) + 1
            data["rules"].append(sample._include(n, change.include.replace("_", "[_]")))
            new.mappings = sample.show(data)
    if change.lob:
        read(Settings, p.settings, "task-settings.json")
        data = json.loads(p.settings)
        data.setdefault("TargetMetadata", {})["LobMaxSize"] = change.lob
        new.settings = sample.show(data)
    if change.boolean:
        read(Endpoint, p.endpoint, "endpoint-settings.json")
        new.endpoint = sample.show(json.loads(p.endpoint) | {"MapBooleanAsBoolean": True})
    if change.key and f"{change.key}_id" not in p.release:
        line = f"\n  {change.key}_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,"
        new.release, n = re.subn(
            rf"(create\s+table\s+(?:if\s+not\s+exists\s+)?[\"]?{change.key}[\"]?\s*\()",
            lambda m: m[1] + line,
            p.release,
            count=1,
            flags=re.I,
        )
        if not n:
            raise Refused(f"release.sql does not create {change.key} in a way that can be changed here. Add the key by hand.")
    return new


def _add(text: str, lines: list[str]) -> str:
    for line in lines:
        if line not in text:
            text = text.rstrip() + ("\n\n" if text.strip() else "") + line + ("\n" if line.startswith("--") else ";\n")
    return text


def steps(p: Plan, queries: list[str]) -> list[dict]:
    """The order of work. `queries` are the report queries that still run on the source after the release.

    Every command names a file of this plan or a table of its reload list.
    """
    base = sample.start()
    out: list[dict] = []

    def step(title: str, note: str, *commands: str) -> None:
        out.append({"title": title, "note": note, "commands": list(commands)})

    after = p.mode == "after"
    step(
        "Stop the task and wait",
        "From now on the source keeps its log for the task. Watch the free storage of the source until the task runs again.",
        "aws dms stop-replication-task --replication-task-arn $TASK",
        "aws dms wait replication-task-stopped --filters Name=replication-task-arn,Values=$TASK",
        'psql "$SOURCE" -c "SELECT slot_name, pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn))'
        ' FROM pg_replication_slots"',
    )
    task = []
    if p.mappings != base["mappings"]:
        task.append("--table-mappings file://table-mappings.json")
    if p.settings != base["settings"]:
        task.append("--replication-task-settings file://task-settings.json")
    if task:
        step(
            "Change the task",
            "Keep task-before.json. It holds the old mappings and settings.",
            "aws dms describe-replication-tasks --filters Name=replication-task-arn,Values=$TASK > task-before.json",
            "aws dms modify-replication-task --replication-task-arn $TASK " + " ".join(task),
            "aws dms wait replication-task-stopped --filters Name=replication-task-arn,Values=$TASK",
        )
    if p.endpoint != base["endpoint"]:
        step(
            "Change both endpoints",
            "The boolean setting has to be on the source and on the target endpoint. Keep endpoints-before.json.",
            "aws dms describe-endpoints --filters Name=endpoint-arn,Values=$SOURCE_ENDPOINT,$TARGET_ENDPOINT"
            " > endpoints-before.json",
            *(
                f"aws dms modify-endpoint --endpoint-arn ${e} --postgre-sql-settings file://endpoint-settings.json"
                for e in ("SOURCE_ENDPOINT", "TARGET_ENDPOINT")
            ),
        )
    if after and p.source_fix.strip():
        step(
            "The app team runs the source fix",
            "This changes the case system. It needs their release window.",
            'psql "$SOURCE" -v ON_ERROR_STOP=1 -f source-fix.sql',
        )
    if p.before_sql.strip():
        step(
            "Prepare the reporting database",
            "A report whose view is dropped here does not work until its view is made again.",
            'psql "$REPORTING" -v ON_ERROR_STOP=1 -f reporting-before.sql',
        )
    if not after:
        step(
            "The app team puts the release in",
            "Compare their file with release.sql first. A changed release needs a new rehearsal.",
            'psql "$SOURCE" -v ON_ERROR_STOP=1 -f release.sql',
        )
    step(
        "Resume the task",
        "Resume, do not restart. A restart copies every table again. Go on when the latency is back to normal.",
        "aws dms start-replication-task --replication-task-arn $TASK --start-replication-task-type resume-processing",
        "aws dms wait replication-task-running --filters Name=replication-task-arn,Values=$TASK",
        "aws dms describe-table-statistics --replication-task-arn $TASK"
        " --query 'TableStatistics[].[TableName,TableState,Inserts,Updates,Deletes]' --output table",
    )
    if p.reload:
        step(
            "Reload " + ", ".join(p.reload),
            "Each table is empty until its load ends. DMS keeps the table shape it read earlier: if a load fails after a"
            " column change, copy that table with a task of its own.",
            "aws dms reload-tables --replication-task-arn $TASK --tables-to-reload "
            + " ".join(f"SchemaName=public,TableName={t}" for t in p.reload),
        )
    if p.after_sql.strip():
        step("Finish the reporting database", "", 'psql "$REPORTING" -v ON_ERROR_STOP=1 -f reporting-after.sql')
    step(
        "Compare the reports",
        "Run each query on both sides. The task's own status does not show missing or cut data.",
        *(f'for db in "$SOURCE" "$REPORTING"; do psql "$db" -c "{_shell(q)} ORDER BY 1"; done' for q in queries),
    )
    if not queries:
        out[-1]["note"] = "None of the old report queries runs after this release. Ask the owners for the new ones."
    return out


def _shell(query: str) -> str:
    return re.sub(r'(["$`\\])', r"\\\1", query)


def way_back(p: Plan) -> str:
    """The views that reporting-before.sql drops, as they are today."""
    dropped = [v for v in sample.REPORTS if re.search(rf"\bdrop\s+view\b[^;]*\b{v}\b", p.before_sql, re.I)]
    return "\n".join(f"CREATE VIEW {v} AS\n{sample.REPORTS[v][1]};\n" for v in dropped) if p.mode == "before" else ""


def markdown(p: Plan, queries: list[str]) -> str:
    when = "before the release" if p.mode == "before" else "after the release"
    out = [
        f"# Runbook: replication, {when}",
        "",
        "Set `TASK`, `SOURCE_ENDPOINT` and `TARGET_ENDPOINT` to the ARNs, and `SOURCE` and `REPORTING` to the connection"
        " strings.",
        "The files in this folder are the ones that were rehearsed.",
        "",
    ]
    for i, s in enumerate(steps(p, queries), 1):
        out += [
            f"## {i}. {s['title']}",
            "",
            *([s["note"], ""] if s["note"] else []),
            "```bash",
            *s["commands"],
            "```",
            "",
        ]
    out += [
        "## Way back",
        "",
        *(
            [
                "Before the release is in: put the old values from the `-before.json` files back"
                + (", run `way-back.sql` on the reporting database" if way_back(p) else "")
                + " and resume the task.",
                "",
                "After the release is in: do not go back to the old settings. Repair the step that failed and go on.",
            ]
            if p.mode == "before"
            else ["The reports were wrong before this work. If a step fails before the task is resumed, leave it stopped."]
        ),
        "",
        "After the task is resumed: reload the table that is wrong.",
        "",
    ]
    return "\n".join(out)


def bundle(p: Plan, queries: list[str]) -> bytes:
    files = {
        "runbook.md": markdown(p, queries),
        "release.sql": p.release,
        "table-mappings.json": p.mappings,
        "task-settings.json": p.settings,
        "endpoint-settings.json": p.endpoint,
        "source-fix.sql": p.source_fix,
        "reporting-before.sql": p.before_sql,
        "reporting-after.sql": p.after_sql,
        "way-back.sql": way_back(p),
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            if text.strip():
                z.writestr(name, text)
    return out.getvalue()
