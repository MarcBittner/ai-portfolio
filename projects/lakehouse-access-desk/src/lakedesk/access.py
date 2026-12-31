"""Reads Unity Catalog style GRANT statements and checks them against a role model. All names are made up."""
import re

PIPELINES = {"sp_ingest", "sp_transform", "sp_reports"}
GROUPS = {"data_engineers", "data_science", "finance_analysts", "bi_analysts", "marketing_activation"}
READERS = {
    "prod.bronze": {"sp_ingest", "sp_transform", "data_engineers"},
    "prod.silver": {"sp_transform", "data_engineers", "data_science"},
    "prod.gold_finance": {"sp_transform", "sp_reports", "finance_analysts", "data_engineers"},
    "prod.gold_marketing": {"sp_transform", "marketing_activation", "bi_analysts", "data_engineers"},
}
WRITERS = {
    "prod.bronze": {"sp_ingest"},
    "prod.silver": {"sp_transform"},
    "prod.gold_finance": {"sp_transform"},
    "prod.gold_marketing": {"sp_transform"},
}
PRIVILEGES = {"SELECT", "MODIFY", "CREATE TABLE", "USE CATALOG", "USE SCHEMA", "ALL PRIVILEGES"}
WRITE = {"MODIFY", "CREATE TABLE"}
LINE = re.compile(r"^GRANT\s+(.+?)\s+ON\s+(CATALOG|SCHEMA|TABLE)\s+([\w.]+)\s+TO\s+`([^`]+)`\s*;?$", re.I)

SAMPLE = """-- Export of current grants (made-up)
GRANT USE CATALOG ON CATALOG prod TO `sp_ingest`;
GRANT USE CATALOG ON CATALOG prod TO `sp_transform`;
GRANT USE CATALOG ON CATALOG prod TO `data_engineers`;
GRANT USE CATALOG ON CATALOG prod TO `finance_analysts`;
GRANT USE SCHEMA, SELECT, MODIFY ON SCHEMA prod.bronze TO `sp_ingest`;
GRANT USE SCHEMA, SELECT ON SCHEMA prod.bronze TO `sp_transform`;
GRANT USE SCHEMA, SELECT, MODIFY ON SCHEMA prod.silver TO `sp_transform`;
GRANT USE SCHEMA, SELECT, MODIFY ON SCHEMA prod.silver TO `data_engineers`;
GRANT USE SCHEMA, SELECT ON SCHEMA prod.gold_finance TO `finance_analysts`;
GRANT SELECT ON TABLE prod.gold_finance.revenue TO `pat.example@example.com`;
GRANT ALL PRIVILEGES ON SCHEMA prod.gold_marketing TO `marketing_activation`;
GRANT SELECT ON TABLE prod.gold_marketing.contacts TO `account users`;
GRANT SELECT ON SCHEMA prod.silver TO `marketing_activation`;
GRANT SELECT ON SCHEMA prod.gold_marketing TO `bi_analysts`;
"""


class BadGrant(ValueError):
    pass


def parse(text):
    grants = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("--"):
            continue
        match = LINE.match(line)
        if not match:
            raise BadGrant(f"line {number}: not a single GRANT ... ON CATALOG|SCHEMA|TABLE ... TO `name` statement")
        privileges = [" ".join(p.upper().split()) for p in match[1].split(",")]
        unknown = [p for p in privileges if p not in PRIVILEGES]
        if unknown:
            raise BadGrant(f"line {number}: unknown privilege {unknown[0]}")
        kind, name, who = match[2].upper(), match[3].lower(), match[4]
        if len(name.split(".")) != {"CATALOG": 1, "SCHEMA": 2, "TABLE": 3}[kind]:
            raise BadGrant(f"line {number}: {name} is not a {kind.lower()} name")
        grants.append({"line": number, "privileges": privileges, "kind": kind, "name": name, "who": who})
    return grants


def statement(verb, privileges, kind, name, who):
    word = "TO" if verb == "GRANT" else "FROM"
    return f"{verb} {', '.join(privileges)} ON {kind} {name} {word} `{who}`;"


def _reason(grant, privilege):
    who, name = grant["who"], grant["name"]
    if who.lower() == "account users":
        return "everyone", "Every account user gets this, in every market."
    if "@" in who:
        return "person", "Granted to a person. Access should come from an Entra ID group, so leaving removes it."
    if who not in PIPELINES | GROUPS:
        return "unknown", "This principal is not in the role model."
    if privilege == "ALL PRIVILEGES":
        return "all", "ALL PRIVILEGES includes writing and every privilege added later."
    if grant["kind"] == "CATALOG":
        return None if privilege == "USE CATALOG" else ("catalog-wide", "Data privileges on a whole catalog skip the layers.")
    schema = ".".join(name.split(".")[:2])
    if schema not in READERS:
        return "unknown", "This schema is not in the role model."
    if privilege in WRITE and who not in WRITERS[schema]:
        return "write", f"Only {', '.join(sorted(WRITERS[schema]))} writes {schema}. People do not write prod."
    if who not in READERS[schema]:
        return "role", f"{who} has no role that reads {schema}."
    return None


def review(text):
    grants = parse(text)
    findings, kept = [], []
    for grant in grants:
        bad = [(p, r) for p in grant["privileges"] if (r := _reason(grant, p))]
        good = [p for p in grant["privileges"] if p not in {p for p, _ in bad}]
        if good:
            kept.append({**grant, "privileges": good})
        if not bad:
            continue
        fix = [statement("REVOKE", [p for p, _ in bad], grant["kind"], grant["name"], grant["who"])]
        schema = ".".join(grant["name"].split(".")[:2])
        if bad[0][1][0] == "all" and grant["who"] in READERS.get(schema, ()):
            fix.append(statement("GRANT", ["USE SCHEMA", "SELECT"], grant["kind"], grant["name"], grant["who"]))
            kept.append({**grant, "privileges": ["USE SCHEMA", "SELECT"]})
        findings.append({"line": grant["line"], "rule": bad[0][1][0], "why": bad[0][1][1], "who": grant["who"],
                         "object": grant["name"], "fix": fix})
    for miss in _missing(kept):
        findings.append(miss)
    return {"grants": len(grants), "findings": findings}


def _missing(grants):
    """Unity Catalog needs USE CATALOG and USE SCHEMA above a SELECT, or the query fails."""
    has = {(p, g["name"], g["who"]) for g in grants for p in g["privileges"]}
    out, seen = [], set()
    for g in grants:
        if g["kind"] == "CATALOG" or "SELECT" not in g["privileges"]:
            continue
        parts = g["name"].split(".")
        for privilege, kind, name in (("USE CATALOG", "CATALOG", parts[0]), ("USE SCHEMA", "SCHEMA", ".".join(parts[:2]))):
            key = (privilege, name, g["who"])
            if key in has or key in seen:
                continue
            seen.add(key)
            out.append({"line": g["line"], "rule": "missing", "who": g["who"], "object": name,
                        "why": f"Has SELECT on {g['name']} but no {privilege} on {name}: its queries fail.",
                        "fix": [statement("GRANT", [privilege], kind, name, g["who"])]})
    return out


def apply_fixes(text):
    """Rewrites the export so that every suggested statement has taken effect."""
    result = review(text)
    state = {}
    for g in parse(text):
        state.setdefault((g["kind"], g["name"], g["who"]), []).extend(g["privileges"])
    for finding in result["findings"]:
        for sql in finding["fix"]:
            verb, rest = sql.split(" ", 1)
            privileges, tail = rest.split(" ON ", 1)
            kind, name, _, who = tail.rstrip(";").split(" ", 3)
            key = (kind, name, who.strip("`"))
            names = privileges.split(", ")
            current = state.get(key, [])
            state[key] = current + names if verb == "GRANT" else [p for p in current if p not in names]
    lines = [statement("GRANT", list(dict.fromkeys(p)), *key) for key, p in state.items() if p]
    return "-- Export after the suggested statements (made-up)\n" + "\n".join(lines) + "\n"
