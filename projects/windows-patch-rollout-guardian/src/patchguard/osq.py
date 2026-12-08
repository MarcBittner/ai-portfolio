"""osquery-style query checks, a read-only runner against the fleet tables, and question-to-SQL."""

import re
import sqlite3

from patchguard import gateway
from patchguard.fleet import CHROME_TARGET, RELEASE_KB, STALE_HOURS, TARGET_BUILD

TABLES = {
    "hosts": "host, ring, owner_group, agent_last_seen_hours, intune_state",
    "os_version": "host, name, build",
    "patches": "host, hotfix_id, installed_on",
    "bitlocker_info": "host, drive_letter, protection_status",
    "uptime": "host, days",
    "logical_drives": "host, device_id, free_gb",
    "programs": "host, name, version",
}
EXPENSIVE = {"file", "hash", "yara", "registry", "process_open_files", "curl", "certificates"}
NEEDS_WHERE = {"programs", "patches"}
HEAVY_INTERVAL = 3600
WRITE = re.compile(r"\b(insert|update|delete|drop|attach|pragma|create|alter|replace|vacuum)\b", re.I)
MAX_ROWS = 200

TEMPLATES = [
    (("behind", "not patched", "old build", "missing the patch", "unpatched"),
     f"SELECT host, build FROM os_version WHERE build < '{TARGET_BUILD}'"),
    (("bitlocker", "encrypt"), "SELECT host, drive_letter FROM bitlocker_info WHERE protection_status = 0"),
    (("disk", "free space", "low space"), "SELECT host, free_gb FROM logical_drives WHERE device_id = 'C:' AND free_gb < 10"),
    (("reboot", "uptime", "restart"), "SELECT host, days FROM uptime WHERE days > 14"),
    (("chrome", "browser", "third-party"),
     f"SELECT host, version FROM programs WHERE name = 'Google Chrome' AND version < '{CHROME_TARGET}'"),
    (("stale", "silent", "not reporting", "agent"),
     f"SELECT host, agent_last_seen_hours FROM hosts WHERE agent_last_seen_hours > {STALE_HOURS}"),
    ((RELEASE_KB.lower(), "kb"), f"SELECT host FROM patches WHERE hotfix_id = '{RELEASE_KB}'"),
]


def lint(sql: str, interval: int = HEAVY_INTERVAL) -> list[dict]:
    s = sql.strip().rstrip(";").strip()
    out: list[dict] = []

    def bad(rule: str, msg: str) -> None:
        out.append({"rule": rule, "message": msg})

    if not s:
        return [{"rule": "empty", "message": "query is empty"}]
    if ";" in s or WRITE.search(s) or not re.match(r"select\b", s, re.I):
        bad("not-read-only", "a fleet query must be a single read-only SELECT")
        return out
    if re.search(r"select\s+(distinct\s+)?\*", s, re.I):
        bad("select-star", "list the columns you need; SELECT * returns every column from every host")
    tables = re.findall(r"\b(?:from|join)\s+([a-z_][a-z_0-9]*)", s, re.I)
    for t in (x.lower() for x in tables):
        if t in EXPENSIVE:
            bad("expensive-table", f"'{t}' scans disk or the registry on every host; constrain by path or use a purpose-built table")
        elif t not in TABLES:
            bad("unknown-table", f"'{t}' is not a table in this fleet schema")
    if len(tables) > 3:
        bad("too-many-joins", "more than three tables in one query is expensive on the endpoint")
    if any(t.lower() in NEEDS_WHERE for t in tables) and not re.search(r"\bwhere\b", s, re.I):
        bad("unbounded-table", "this table can return hundreds of rows per host; add a WHERE clause")
    if interval < 60:
        bad("interval-too-short", "a scheduled query may not run more often than every 60 seconds")
    elif interval < HEAVY_INTERVAL and any(t.lower() in NEEDS_WHERE for t in tables):
        bad("interval-too-short", f"programs/patches are heavy: schedule at {HEAVY_INTERVAL} seconds or more")
    return out


def run(db: sqlite3.Connection, sql: str, stale_hosts: set[str], fleet_size: int) -> dict:
    cur = db.execute(sql.strip().rstrip(";"))
    cols = [c[0] for c in cur.description]
    rows = [dict(zip(cols, r, strict=True)) for r in cur.fetchmany(MAX_ROWS)]
    if "host" in cols:
        for r in rows:
            r["_stale"] = r["host"] in stale_hosts
    return {
        "columns": cols,
        "rows": rows,
        "truncated": len(rows) == MAX_ROWS,
        "stale_rows": sum(bool(r.get("_stale")) for r in rows),
        "hosts_without_fresh_result": len(stale_hosts),
        "fleet": fleet_size,
    }


def template_for(question: str) -> str | None:
    q = question.lower()
    for words, sql in TEMPLATES:
        if any(w in q for w in words):
            return sql
    return None


SYSTEM = "You write one SQLite SELECT statement for a Windows fleet inventory. Reply with the SQL only."


def llm_sql(question: str, visitor: str) -> tuple[str, str, str]:
    schema = "\n".join(f"{t}({c})" for t, c in TABLES.items())
    prompt = (
        f"Tables:\n{schema}\nbuild strings compare as text, target build is {TARGET_BUILD}.\n"
        f"Question: {question}\nSQL:"
    )
    text, tier, label = gateway.chat(SYSTEM, prompt, visitor, max_tokens=90)
    m = re.search(r"select\b.*", text.replace("```sql", "").replace("```", ""), re.I | re.S)
    return (m.group(0).strip() if m else text.strip()), tier, label


def question_to_sql(question: str, engine: str, visitor: str = "") -> dict:
    fallback = template_for(question)
    if engine == "llm":
        try:
            sql, tier, label = llm_sql(question, visitor)
            problems = lint(sql)
            if not problems:
                return {"sql": sql, "engine": "llm", "tier": tier, "label": label, "lint": [], "note": "model query passed the linter"}
            note = "model query rejected by the linter: " + "; ".join(p["rule"] for p in problems)
            return {"sql": fallback or sql, "engine": "template" if fallback else "llm", "tier": tier,
                    "label": label, "lint": [] if fallback else problems, "note": note + (" (template used)" if fallback else "")}
        except gateway.GatewayError as e:
            note = f"model unavailable ({e}); template used"
            return {"sql": fallback, "engine": "template", "tier": "offline", "label": "", "lint": [], "note": note}
    return {"sql": fallback, "engine": "template", "tier": "offline", "label": "", "lint": [],
            "note": "" if fallback else "no template matches this question"}
