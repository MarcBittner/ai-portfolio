"""Column lineage, role-based masking, and the Snowflake statements that would enforce it."""

from .data import SOURCE, TABLES

# warehouse column -> (source fields, transformation, class, reports that read it)
LINEAGE = {
    "dim_client.client_id": (["intake.client.client_id"], "copied", "internal", ["Revenue by client", "Open matters"]),
    "dim_client.client_name": (["intake.client.name"], "trimmed", "confidential", ["Revenue by client", "Open matters"]),
    "dim_client.tax_id": (["intake.client.tax_id"], "copied", "restricted", []),
    "dim_client.contact_email": (["intake.client.contact_email"], "lower case", "personal", ["Billing contacts"]),
    "dim_matter.matter_id": (["practice.matter.matter_id"], "copied", "internal", ["Open matters", "Revenue by client"]),
    "dim_matter.title": (["practice.matter.title"], "copied", "confidential", ["Open matters"]),
    "dim_matter.lead": (["practice.matter.lead"], "copied", "internal", ["Open matters"]),
    "fct_time.hours": (["billing.time_entry.hours"], "summed per matter and day", "internal", ["Revenue by client", "Utilisation"]),
    "fct_time.amount": (["billing.time_entry.hours", "billing.time_entry.rate"], "hours × rate", "confidential", ["Revenue by client"]),
}

SOURCE_FIELDS = sorted({f for v in LINEAGE.values() for f in v[0]})

ROLES = {
    "ANALYST": {"sees": {"internal"}, "matters": None},
    "BILLING": {"sees": {"internal", "confidential", "personal"}, "matters": None},
    "MATTER_TEAM": {"sees": {"internal", "confidential"}, "matters": ["M-2001", "M-2003"]},
    "PRIVACY_OFFICER": {"sees": {"internal", "confidential", "personal", "restricted"}, "matters": None},
}

CLASS_OF = {
    "name": "confidential",
    "tax_id": "restricted",
    "contact_email": "personal",
    "title": "confidential",
    "rate": "confidential",
}


def impact(field: str) -> dict:
    if field not in SOURCE_FIELDS:
        raise KeyError(field)
    columns = [
        {"column": c, "how": how, "class": cls, "reports": reports}
        for c, (sources, how, cls, reports) in LINEAGE.items()
        if field in sources
    ]
    return {"field": field, "columns": columns, "reports": sorted({r for c in columns for r in c["reports"]})}


def view(role: str) -> dict:
    spec = ROLES[role]
    matters = {r[0]: r for r in SOURCE["matter"]}
    allowed = spec["matters"] or list(matters)
    clients = {matters[m][1] for m in allowed}
    out = {}
    for table, cols in TABLES.items():
        rows = []
        for row in SOURCE[table]:
            record = dict(zip(cols, row, strict=True))
            if table == "client" and record["client_id"] not in clients:
                continue
            if table != "client" and record["matter_id"] not in allowed:
                continue
            for col in cols:
                if CLASS_OF.get(col, "internal") not in spec["sees"]:
                    record[col] = "••••"
            rows.append(record)
        out[table] = rows
    return {"role": role, "tables": out}


def snowflake_sql() -> str:
    lines = [f"CREATE ROLE IF NOT EXISTS {role};" for role in ROLES]
    for col, cls in CLASS_OF.items():
        roles = ", ".join(f"'{r}'" for r, s in ROLES.items() if cls in s["sees"])
        kind = "NUMBER" if col == "rate" else "STRING"
        mask = "NULL" if kind == "NUMBER" else "'****'"
        table = next(t for t, cols in TABLES.items() if col in cols)
        lines += [
            f"\nCREATE OR REPLACE MASKING POLICY mask_{col} AS (v {kind}) RETURNS {kind} ->",
            f"  CASE WHEN CURRENT_ROLE() IN ({roles}) THEN v ELSE {mask} END;",
            f"ALTER TABLE {table} MODIFY COLUMN {col} SET MASKING POLICY mask_{col};",
        ]
    team = ", ".join(f"'{m}'" for m in ROLES["MATTER_TEAM"]["matters"])
    lines += [
        "\nCREATE OR REPLACE ROW ACCESS POLICY matter_wall AS (m STRING) RETURNS BOOLEAN ->",
        f"  CURRENT_ROLE() <> 'MATTER_TEAM' OR m IN ({team});",
        "ALTER TABLE matter ADD ROW ACCESS POLICY matter_wall ON (matter_id);",
        "ALTER TABLE time_entry ADD ROW ACCESS POLICY matter_wall ON (matter_id);",
        "\nCREATE OR REPLACE ROW ACCESS POLICY client_wall AS (c STRING) RETURNS BOOLEAN ->",
        "  CURRENT_ROLE() <> 'MATTER_TEAM' OR EXISTS (SELECT 1 FROM matter WHERE client_id = c",
        f"    AND matter_id IN ({team}));",
        "ALTER TABLE client ADD ROW ACCESS POLICY client_wall ON (client_id);",
    ]
    return "\n".join(lines)
