"""Compares tonight's papers with each other and with the database before anything starts."""
import json
import re
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .samples import build
from .sql import batches, cannot_run, no_comments, setvars

NS = "{http://schemas.microsoft.com/sqlserver/dac/DeployReport/2012/02}"
# key, what happens, planned minutes
STEPS = [("tell", "Tell the customer and the bridge", 2), ("stop", "Stop the web application and drain the queue", 5),
         ("backup", "Back up the database and verify the copy", 12), ("runonce", "Run the run-once script", 3),
         ("script", "Run the database script", 8), ("web", "Deploy the web containers", 7),
         ("admin", "Copy the admin tool to the Citrix servers", 10), ("validate", "Check the deployment", 10),
         ("handover", "Hand over to the customer", 3)]

START_APP = 5


def clock(text: str) -> int:
    if not (m := re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", text)):
        raise ValueError("Use a time such as 21:00")
    return int(m[1]) * 60 + int(m[2])


def window(ticket: dict) -> tuple[int, int]:
    start, end = clock(ticket["start"]), clock(ticket["end"])
    return start, end if end > start else end + 24 * 60


def tenant_values(text: str) -> tuple[str, dict[str, dict[str, object]], set[str]]:
    """Tenant name, values by environment name, names of the sensitive ones. A later project's name is added to a
    variable that an earlier project has too."""
    d = json.loads(text)
    names = d.get("Environments", {})
    values, sensitive, taken = {}, set(), set()
    for project in d["ProjectVariables"].values():
        label = {t["Id"]: t["Name"] for t in project["Templates"]}
        label = {i: f"{x} of {project.get('ProjectName', 'another project')}" if x in taken else x for i, x in label.items()}
        taken |= set(label.values())
        sensitive |= {label[t["Id"]] for t in project["Templates"]
                      if t.get("DisplaySettings", {}).get("Octopus.ControlType") == "Sensitive"}
        for env, cells in project["Variables"].items():
            into = values.setdefault(names.get(env, env), {})
            for id_, name in label.items():
                into[name] = cells.get(id_)
    return d.get("TenantName", ""), values, sensitive


def dropped(script: str) -> set[str]:
    out = set()
    for b in batches(script):
        for table, columns in re.findall(r"(?i)ALTER\s+TABLE\s+(?:\[?dbo\]?\.)?\[?(\w+)\]?\s+DROP\s+COLUMN\s+([^;]+)", b.text):
            for column in columns.split(","):
                if m := re.match(r"(?i)\s*(?:COLUMN\s+)?\[?(\w+)", column):
                    out.add(f"[dbo].[{table}].[{m[1]}]")
        for table in re.findall(r"(?i)DROP\s+TABLE\s+(?:\[?dbo\]?\.)?\[?(\w+)", b.text):
            out.add(f"[dbo].[{table}]")
    return out


def rows_at_risk(items: set[str], duplicate: bool) -> dict[str, int | None]:
    """How many rows of the customer's database hold a value in a column (or table) that goes away."""
    out = {}
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "customer.db"
        build(path, duplicate)
        db = sqlite3.connect(path)
        for item in items:
            parts = re.findall(r"\[(\w+)\]", item)[1:]
            try:
                where = f" WHERE [{parts[1]}] IS NOT NULL" if len(parts) > 1 else ""
                out[item] = db.execute(f"SELECT COUNT(*) FROM [{parts[0]}]{where}").fetchone()[0]
            except sqlite3.Error:
                out[item] = None
        db.close()
    return out


def way_back(n: dict) -> int:
    """Minutes from the decision to roll back until the customer has the old version again."""
    return n["times"]["restore"] + n["times"]["recheck"] + START_APP + STEPS[-1][2]


def created(report: str) -> set[str]:
    """Tables and indexes that the deploy report creates or changes."""
    out = set()
    for op in ET.fromstring(report.strip().encode()).iter(f"{NS}Operation"):
        for item in op.iter(f"{NS}Item"):
            if op.get("Name") != "Drop" and item.get("Type") in ("SqlTable", "SqlIndex"):
                out.add(re.findall(r"\w+", item.get("Value", "") or "?")[-1])
    return out


def check(n: dict) -> list[dict]:
    found = []

    def add(id_, level, title, text, where, owner=""):
        found.append({"id": id_, "level": level, "title": title, "text": text, "where": where, "owner": owner})

    t = n["ticket"]
    if t["approval"] == "Approved":
        add("approval", "ok", "The change is approved", f"{t['number']} is approved.", "Ticket")
    else:
        add("approval", "block", "The change is not approved", f"{t['number']} says {t['approval'] or 'nothing'}. "
            "Without an approval nothing starts.", "Ticket", "Change manager")

    start, end = window(t)
    until_script = sum(m for k, _, m in STEPS[:5])
    total, back = sum(m for *_, m in STEPS), way_back(n)
    fits = start + max(total, until_script + back) <= end
    text = (f"The steps take {total} minutes. If the database script fails at its end, minute {until_script}, rolling back "
            f"takes {back} more. The window has {end - start}.")
    add("window", "ok" if fits else "block", "There is time to roll back" if fits else "There is no time to roll back", text,
        "Ticket", "" if fits else "Change manager")

    _variables(n, t, add)
    _script(n, t, add)
    _report(n, add)
    order = {"block": 0, "ok": 1}
    return sorted(found, key=lambda f: order[f["level"]])


def _variables(n, t, add):
    where = "Tenant variables"
    try:
        tenant, values, sensitive = tenant_values(n["variables"])
        mine = values[t["environment"]]
    except KeyError as e:
        return add("variables", "block", "The variables cannot be read", f"{e} is missing in the tenant variables.", where, "You")
    except (ValueError, AttributeError, TypeError, RecursionError):
        return add("variables", "block", "The variables cannot be read", "This is not the JSON of a tenant's variables.",
                   where, "You")
    others = {e: v for e, v in values.items() if e != t["environment"]}
    if tenant != t["customer"]:
        add("tenant", "block", "Wrong customer", f"The variables belong to {tenant or 'nobody'}, the ticket is for "
            f"{t['customer']}.", where, "You")
    db = mine.get("DatabaseName")
    if db != t["database"]:
        twin = next((e for e, v in others.items() if v.get("DatabaseName") == db), "")
        add("database", "block", "The release would go to another database",
            f"DatabaseName for {t['environment']} is {db or 'empty'}" + (f", the same as for {twin}" if twin else "")
            + f". The ticket says {t['database']}.", where, "You")
    else:
        add("database", "ok", "Ticket and variables name one database", f"Both say {db}.", where)
    clean = True
    for name, value in mine.items():
        if name in sensitive:
            if isinstance(value, str) and value:
                clean = False
                add(f"secret:{name}", "block", "A password stands in plain text", f"{name} for {t['environment']} is "
                    "readable in this file. Have it changed, then store it as a sensitive value.", where, "DBA")
            elif not (isinstance(value, dict) and value.get("HasValue")):
                clean = False
                add(f"empty:{name}", "block", "A value is missing", f"{name} for {t['environment']} is not set.", where, "You")
        elif value in (None, ""):
            clean = False
            add(f"empty:{name}", "block", "A value is missing", f"{name} for {t['environment']} is empty.", where, "You")
        elif name != "DatabaseName" and (twin := next((e for e, v in others.items() if v.get(name) == value), "")):
            clean = False
            add(f"same:{name}", "block", f"{t['environment']} points at {twin}", f"{name} is {value} in both.", where, "You")
    if clean:
        add("values", "ok", "The other variables are set", f"No value of {t['environment']} is empty or shared with "
            f"{' or '.join(others) or 'another environment'}, and the password is stored as sensitive.", where)


def _script(n, t, add):
    where, text = "Database script", no_comments(n["script"])
    v = setvars(n["script"])
    if v.get("DatabaseName") != t["database"]:
        add("script-db", "block", "The script was made for another database", f"Its DatabaseName is "
            f"{v.get('DatabaseName') or 'not set'}, the ticket says {t['database']}.", where, "Dev Support")
    if v.get("ReleaseVersion") != t["release"]:
        add("release", "block", "The script is not the approved release", f"It carries {v.get('ReleaseVersion') or 'no version'}"
            f", the ticket approves {t['release']}.", where, "Dev Support")
    wrong = ""
    for key, name in (("script", where), ("runonce", "Run-once script")):
        used = re.findall(r"(?im)^\s*USE\s+\[?([^\]\s;]+)", no_comments(n[key]))
        other = next((u for u in used if u not in ("$(DatabaseName)", t["database"])), "")
        if other:
            add(f"use:{key}", "block", "The script changes to another database", f"It says USE {other}.", name, "Dev Support")
        if found := cannot_run(n[key]):
            add(f"cannot-run:{key}", "block", "This page cannot run the script", f"{found} That may be right for SQL Server. "
                "Here only table, column, index and data changes run.", name, "You")
        wrong = wrong or other
    if not re.search(r"(?im)^\s*:on error exit\s*$", text):
        add("on-error", "block", "The script would run on after an error", "The line :on error exit is missing.", where,
            "Dev Support")
    if v.get("DatabaseName") == t["database"] and v.get("ReleaseVersion") == t["release"] and not wrong:
        add("release", "ok", "The script is the approved release", f"{t['release']} for {t['database']}.", where)


def _report(n, add):
    where = "Deploy report"
    try:
        if "<!" in n["report"].replace("<!--", ""):
            raise ValueError
        root = ET.fromstring(n["report"].strip().encode())
        if root.tag != f"{NS}DeploymentReport":
            raise ValueError
    except (ET.ParseError, ValueError):
        return add("report", "block", "The deploy report cannot be read", "This is not the XML of a deploy report.", where, "You")
    issues = [i.get("Value", "") for i in root.iter(f"{NS}Issue") if i.get("Value")]
    named = {}
    for text in issues:
        m = re.search(r"\[dbo\]\.\[\w+\](?:\.\[\w+\])?", text)
        named[m[0] if m else text[:120]] = text
    by = {item: "database script" for item in dropped(n["script"])}
    by |= {item: "run-once script" for item in dropped(n["runonce"])}
    drops = set(by)
    rows = rows_at_risk({k for k in [*named, *drops] if k.startswith("[dbo]")}, n["trouble"] == "duplicates")
    for item, text in named.items():
        count = rows.get(item)
        if "being dropped" in text and item.startswith("[dbo]") and item not in drops:
            add(f"not-in-script:{item}", "block", "The report names a drop that is not in the script",
                f"{item} goes away in the report only. Report and script are not from the same build.", where, "Dev Support")
        elif count == 0:
            add(f"loss:{item}", "ok", "A drop that loses nothing", f"{item} goes away. No row holds a value in it.", where)
        elif item in n["signoffs"]:
            add(f"loss:{item}", "ok", "Data loss, signed off by the DBA", f"{item} goes away. "
                f"The DBA agreed in the ticket to lose the values in {count if count is not None else 'an unknown number of'} "
                "rows.", where)
        else:
            what = f"{item} goes away, and {count} rows hold a value in it." if count is not None else text
            add(f"loss:{item}", "block", "Data would be lost", f"{what} The DBA has to agree in the ticket.", where, "DBA")
    for item in sorted(drops - set(named)):
        add(f"unreported:{item}", "block", "A script drops more than the report says",
            f"The {by[item]} drops {item} and the report does not mention it. Nobody has reviewed this loss.", where,
            "Dev Support")
