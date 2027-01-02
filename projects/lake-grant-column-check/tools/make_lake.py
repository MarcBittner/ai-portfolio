"""Writes the made-up lake: Terraform files, plan JSON, today's grants and the owners' list.

The plan files are written here in Terraform's JSON plan format. Terraform itself is not run.
Run from the project folder: python tools/make_lake.py
"""

import copy
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "src" / "lakecheck" / "data"
TF = DATA / "terraform"
ACCOUNT = "111122223333"
BUCKET = "pump-lake-example"
PROVIDER = "registry.terraform.io/hashicorp/aws"


def arn(role):
    return f"arn:aws:iam::{ACCOUNT}:role/{role}"


def cols(text):
    """'a b:int c!' -> names with types; a trailing ! marks a personal column, ~ an open one."""
    out = []
    for word in text.split():
        level = "personal" if word.endswith("!") else "open" if word.endswith("~") else "internal"
        name, _, kind = word.rstrip("!~").partition(":")
        out.append((name, kind or "string", level))
    return out


DATABASES = {
    "maintenance": ("maintenance", {
        "repair_orders": "order_id:int pump_id:int site_id:int opened_on:date due_on:date status priority "
                         "fault_code labour_hours:double parts_cost:double next_service_on:date "
                         "technician_name! technician_phone! site_contact!",
        "pump_assets": "pump_id:int site_id:int model serial_number installed_on:date rated_flow:double "
                       "rated_head:double motor_kw:double warranty_until:date",
        "service_intervals": "model interval_months:int checklist_code parts_kit estimated_hours:double "
                             "valid_from:date valid_to:date approved_rev",
        "parts_used": "order_id:int part_no description quantity:int unit_cost:double van_id:int batch "
                      "used_on:date",
        "fault_codes": "fault_code~ label~ severity:int system~ advice~ updated_on:date retired:int",
    }),
    "customers": ("customers", {
        "accounts": "account_id:int account_name segment region opened_on:date credit_band status "
                    "owner_team currency",
        "sites": "site_id:int account_id:int town postcode_area pump_count:int access_note "
                 "site_manager_name! site_manager_phone! visit_window",
        "contacts": "contact_id:int account_id:int contact_name! phone! email! birth_date! role_title "
                    "preferred_channel consent_on:date",
        "contracts": "contract_id:int account_id:int starts_on:date ends_on:date tier annual_value:double "
                     "response_hours:int renewal_state signed_on:date",
    }),
    "sales": ("sales", {
        "quotes": "quote_id:int account_id:int quoted_on:date amount:double margin:double status valid_until:date "
                  "channel",
        "orders": "order_id:int quote_id:int placed_on:date amount:double ship_state region channel "
                  "closed_on:date",
        "price_list": "part_no~ description~ list_price:double~ currency~ valid_from:date~ valid_to:date~ "
                      "family~ unit~",
        "leads": "lead_id:int lead_name! lead_phone! lead_email! source interest stage created_on:date "
                 "score:int",
    }),
    "finance": ("finance", {
        "invoices": "invoice_id:int account_id:int issued_on:date due_on:date amount:double tax:double status "
                    "currency paid_on:date",
        "payments": "payment_id:int invoice_id:int received_on:date amount:double method bank_batch reversed:int "
                    "currency",
        "ledger": "entry_id:int booked_on:date account_code debit:double credit:double cost_center period "
                  "source_doc",
        "cost_centers": "cost_center label manager_role budget:double year:int region active:int code_group",
    }),
    "hr": ("people", {
        "employees": "employee_id:int full_name! home_address! phone! birth_date! team job_grade "
                     "hired_on:date depot",
        "payroll": "employee_id:int period iban! gross_pay:double! tax_number! overtime_hours:double "
                   "currency run_on:date",
        "absences": "employee_id:int from_day:date to_day:date kind reason_note! approved:int "
                    "hours:double cover_team",
        "certifications": "employee_id:int holder_name! course passed_on:date valid_until:date provider_code "
                          "level:int renewal_due:int",
    }),
    "operations": ("operations", {
        "pump_readings": "pump_id:int read_at:timestamp flow:double head:double power_kw:double "
                         "vibration:double temperature:double run_hours:double state",
        "vibration_alerts": "alert_id:int pump_id:int raised_at:timestamp peak:double band cleared_at:timestamp "
                            "action_code severity:int",
        "van_stock": "van_id:int part_no on_hand:int minimum:int last_count_on:date depot bin reorder:int "
                     "reserved:int",
    }),
}

PII = ("technician_name", "technician_phone", "site_contact")

READERS = [
    {"id": "platform_sync", "label": "Outside data platform", "engine": "full_table",
     "how": "fetches whole tables; cannot hide single columns", "personal_ok": []},
    {"id": "maintenance_planner", "label": "Maintenance planner", "engine": "athena",
     "how": "queries with Athena, which can hide columns", "personal_ok": ["maintenance.repair_orders"]},
    {"id": "field_analyst", "label": "Field service analyst", "engine": "athena",
     "how": "queries with Athena", "personal_ok": []},
    {"id": "finance_analyst", "label": "Finance analyst", "engine": "athena",
     "how": "queries with Athena", "personal_ok": []},
    {"id": "sales_desk", "label": "Sales desk", "engine": "athena", "how": "queries with Athena",
     "personal_ok": []},
    {"id": "support_desk", "label": "Customer support", "engine": "athena", "how": "queries with Athena",
     "personal_ok": ["customers.contacts", "customers.sites"]},
    {"id": "payroll_clerk", "label": "Payroll clerk", "engine": "athena", "how": "queries with Athena",
     "personal_ok": ["hr.payroll"]},
    {"id": "pipeline_engineer", "label": "Pipeline engineer", "engine": "athena",
     "how": "runs the loading jobs, reads the files directly", "personal_ok": ["*"]},
]


def hcl_value(value, indent):
    if isinstance(value, str):
        return json.dumps(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(hcl_value(v, indent) for v in value) + "]"
    return str(value)


def hcl_body(values, indent=1):
    """Lists of dicts are blocks, everything else is an argument."""
    pad = "  " * indent
    plain = [(k, v) for k, v in values.items() if not (isinstance(v, list) and v and isinstance(v[0], dict))]
    width = max((len(k) for k, _ in plain), default=0)
    lines = [f"{pad}{k.ljust(width)} = {hcl_value(v, indent)}" for k, v in plain]
    for key, blocks in values.items():
        if isinstance(blocks, list) and blocks and isinstance(blocks[0], dict):
            for block in blocks:
                if lines:
                    lines.append("")
                lines += [f"{pad}{key} {{", *hcl_body(block, indent + 1), f"{pad}}}"]
    return lines


def hcl(resource):
    kind, name, values = resource
    if kind == "aws_iam_role_policy":
        document = json.dumps(json.loads(values["policy"]), indent=2).split("\n")
        body = [f'  name = "{values["name"]}"', f'  role = "{values["role"]}"', "",
                "  policy = <<-JSON", *("    " + line for line in document), "  JSON"]
    else:
        body = hcl_body(values)
    return "\n".join([f'resource "{kind}" "{name}" {{', *body, "}"]) + "\n"


def table(db, name, columns, prefix=None):
    return ("aws_glue_catalog_table", prefix or f"{db}_{name}", {
        "database_name": db,
        "name": name,
        "storage_descriptor": [{"location": f"s3://{BUCKET}/{db}/{name}/",
                                "columns": [{"name": c, "type": t} for c, t, _ in columns]}],
    })


def tags_on(name, target, tags):
    return ("aws_lakeformation_resource_lf_tags", name,
            {**target, "lf_tag": [{"key": k, "value": v} for k, v in tags.items()]})


def tag_grant(name, role, expression, permissions=("SELECT",)):
    return ("aws_lakeformation_permissions", name, {
        "principal": arn(role),
        "permissions": list(permissions),
        "lf_tag_policy": [{"resource_type": "TABLE",
                           "expression": [{"key": k, "values": v} for k, v in expression.items()]}],
    })


def name_grant(name, role, db, tab):
    return ("aws_lakeformation_permissions", name, {
        "principal": arn(role), "permissions": ["SELECT"],
        "table": [{"database_name": db, "name": tab}],
    })


def role_policy(role, extra=()):
    statements = [{"Effect": "Allow", "Action": ["glue:GetDatabase", "glue:GetTable", "glue:GetPartitions",
                                                 "lakeformation:GetDataAccess"], "Resource": "*"}, *extra]
    return ("aws_iam_role_policy", role, {
        "name": f"{role}_lake", "role": role,
        "policy": json.dumps({"Version": "2012-10-17", "Statement": statements}),
    })


def today_files():
    files = {"tags.tf": [], "catalog.tf": [], "roles.tf": [], "grants.tf": [], "settings.tf": []}
    for key, values in {"domain": [d for d, _ in DATABASES.values()],
                        "sensitivity": ["open", "internal", "personal"],
                        "sharing": ["platform"]}.items():
        files["tags.tf"].append(("aws_lakeformation_lf_tag", key, {"key": key, "values": values}))
    for db, (domain, tables) in DATABASES.items():
        files["catalog.tf"].append(("aws_glue_catalog_database", db, {"name": db}))
        files["tags.tf"].append(tags_on(db, {"database": [{"name": db}]},
                                        {"domain": domain, "sensitivity": "internal"}))
        for name, text in tables.items():
            columns = cols(text)
            files["catalog.tf"].append(table(db, name, columns))
            for level in ("personal", "open"):
                chosen = [c for c, _, lv in columns if lv == level]
                if chosen:
                    target = {"table_with_columns": [{"database_name": db, "name": name, "column_names": chosen}]}
                    files["tags.tf"].append(tags_on(f"{db}_{name}_{level}", target, {"sensitivity": level}))
    lake = f"arn:aws:s3:::{BUCKET}"
    for reader in READERS:
        role, extra = reader["id"], []
        if role == "platform_sync":
            extra = [{"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"],
                      "Resource": "arn:aws:s3:::pump-platform-staging-example/*"}]
        if role == "pipeline_engineer":
            extra = [{"Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"], "Resource": f"{lake}/*"}]
        files["roles.tf"].append(role_policy(role, extra))
    files["grants.tf"] += [
        tag_grant("planner_maintenance", "maintenance_planner", {"domain": ["maintenance"]}),
        tag_grant("analyst_operations", "field_analyst", {"domain": ["operations"]}),
        tag_grant("finance", "finance_analyst", {"domain": ["finance"]}),
        tag_grant("sales", "sales_desk", {"domain": ["sales"], "sensitivity": ["open", "internal"]}),
        tag_grant("support", "support_desk", {"domain": ["customers"], "sensitivity": ["internal"]}),
        name_grant("payroll", "payroll_clerk", "hr", "payroll"),
    ]
    files["settings.tf"].append(("aws_lakeformation_data_lake_settings", "lake", {
        "admins": [arn("lake_admin")], "allow_full_table_external_data_access": True}))
    return files


HAND_GRANTS = [
    # Made in the console long ago, so no Terraform file mentions them.
    {"Principal": {"DataLakePrincipalIdentifier": arn("field_analyst")},
     "Resource": {"Table": {"CatalogId": ACCOUNT, "DatabaseName": "maintenance", "Name": "repair_orders"}},
     "Permissions": ["SELECT"], "PermissionsWithGrantOption": []},
    {"Principal": {"DataLakePrincipalIdentifier": arn("support_desk")},
     "Resource": {"TableWithColumns": {"CatalogId": ACCOUNT, "DatabaseName": "customers", "Name": "contacts",
                                       "ColumnWildcard": {"ExcludedColumnNames": ["birth_date"]}}},
     "Permissions": ["SELECT"], "PermissionsWithGrantOption": []},
]


def listed(resource):
    """A Terraform grant as `aws lakeformation list-permissions` reports it."""
    values = resource[2]
    if "lf_tag_policy" in values:
        policy = values["lf_tag_policy"][0]
        target = {"LFTagPolicy": {"CatalogId": ACCOUNT, "ResourceType": policy["resource_type"], "Expression": [
            {"TagKey": e["key"], "TagValues": e["values"]} for e in policy["expression"]]}}
    else:
        t = values["table"][0]
        target = {"Table": {"CatalogId": ACCOUNT, "DatabaseName": t["database_name"], "Name": t["name"]}}
    return {"Principal": {"DataLakePrincipalIdentifier": values["principal"]}, "Resource": target,
            "Permissions": values["permissions"], "PermissionsWithGrantOption": []}


SHARED = [c for c in cols(DATABASES["maintenance"][1]["repair_orders"]) if c[0] not in PII]

CHOICES = {
    "a-name": ("Name the table in the grant", [
        name_grant("platform_repair_orders", "platform_sync", "maintenance", "repair_orders")]),
    "b-tag": ("Grant everything tagged maintenance", [
        tag_grant("platform_maintenance", "platform_sync", {"domain": ["maintenance"]})]),
    "c-tag-internal": ("Grant what is tagged maintenance AND internal", [
        tag_grant("platform_internal", "platform_sync",
                  {"domain": ["maintenance"], "sensitivity": ["internal"]})]),
    "d-second-table": ("Publish a second table without the three columns", [
        table("maintenance", "repair_orders_shared", SHARED),
        tags_on("repair_orders_shared",
                {"table": [{"database_name": "maintenance", "name": "repair_orders_shared"}]},
                {"sharing": "platform"}),
        tag_grant("platform_shared", "platform_sync", {"sharing": ["platform"]}),
    ]),
}


def choice_hcl(key, resources):
    """The files of one pull request, by name."""
    title = f"# Pull request: {CHOICES[key][0][0].lower()}{CHOICES[key][0][1:]}\n"
    if key != "d-second-table":
        return {"change.tf": title + "\n".join(hcl(r) for r in resources)}
    pairs = [f"[{json.dumps(c)}, {json.dumps(t)}]" for c, t, _ in SHARED]
    lines = ["locals {", "  shared_columns = ["]
    lines += ["    " + ", ".join(pairs[i:i + 3]) + "," for i in range(0, len(pairs), 3)]
    lines += ["  ]", "}", "",
              'resource "aws_glue_catalog_table" "maintenance_repair_orders_shared" {',
              '  database_name = "maintenance"', '  name          = "repair_orders_shared"', "",
              "  storage_descriptor {",
              f'    location = "s3://{BUCKET}/maintenance/repair_orders_shared/"',
              '    dynamic "columns" {',
              "      for_each = local.shared_columns",
              "      content {", "        name = columns.value[0]", "        type = columns.value[1]", "      }",
              "    }", "  }", "}", ""]
    return {"change.tf": title + "\n".join(hcl(r) for r in resources[1:]), "table.tf": "\n".join(lines)}


def entry(resource):
    kind, name, values = resource
    return {"address": f"{kind}.{name}", "mode": "managed", "type": kind, "name": name,
            "provider_name": PROVIDER, "values": copy.deepcopy(values)}


def plan(today, added):
    resources = [entry(r) for r in today + added]
    new = {f"{k}.{n}" for k, n, _ in added}
    changes = []
    for r in resources:
        created = r["address"] in new
        changes.append({k: r[k] for k in ("address", "mode", "type", "name", "provider_name")} | {"change": {
            "actions": ["create"] if created else ["no-op"],
            "before": None if created else r["values"],
            "after": r["values"], "after_unknown": {}}})
    return {"format_version": "1.2", "planned_values": {"root_module": {"resources": resources}},
            "resource_changes": changes}


def sample_rows():
    """Invented repair orders. Phone numbers are from the range kept for fiction."""
    names = [c for c, _, _ in cols(DATABASES["maintenance"][1]["repair_orders"])]
    rows = []
    for i in range(1, 13):
        rows.append(dict(zip(names, [
            4100 + i, 700 + i * 7 % 40, 30 + i % 9, f"2026-12-{i + 10:02d}", f"2027-01-{i + 5:02d}",
            ["open", "planned", "waiting for parts"][i % 3], ["normal", "high"][i % 2],
            f"F{10 + i % 6}", 1.5 + i % 4, 40.0 + i * 12.5, f"2027-0{1 + i % 6}-15",
            f"Sample Technician {i % 5 + 1}", f"+1 555 01{40 + i % 5:02d}", f"Sample Contact {i}, +1 555 01{i + 10}",
        ])))
    return names, rows


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def main():
    files = today_files()
    today = [r for group in files.values() for r in group]
    for filename, group in files.items():
        write(TF / "today" / filename, "\n".join(hcl(r) for r in group))
    for key, (_, added) in CHOICES.items():
        for filename, text in choice_hcl(key, added).items():
            write(TF / key / filename, text)
        write(DATA / "plans" / f"{key}.json", json.dumps(plan(today, added), indent=1) + "\n")
    grants = [listed(r) for r in files["grants.tf"]] + HAND_GRANTS
    write(DATA / "grants.json", json.dumps({"PrincipalResourcePermissions": grants}, indent=1) + "\n")
    columns = {f"{db}.{t}": {c: level for c, _, level in cols(text)}
               for db, (_, tables) in DATABASES.items() for t, text in tables.items()}
    columns["maintenance.repair_orders_shared"] = {c: level for c, _, level in SHARED}
    owners = {"readers": READERS, "columns": columns, "request": {
        "reader": "platform_sync", "label": "repair orders",
        "tables": ["maintenance.repair_orders", "maintenance.repair_orders_shared"],
        "needed": [c for c, _, _ in SHARED]}}
    write(DATA / "owners.json", json.dumps(owners, indent=1) + "\n")
    names, rows = sample_rows()
    write(DATA / "rows.json", json.dumps({"columns": names, "rows": rows}, indent=1) + "\n")
    write(DATA / "choices.json", json.dumps({k: label for k, (label, _) in CHOICES.items()}, indent=1) + "\n")
    total = sum(len(v) for k, v in columns.items() if not k.endswith("_shared"))
    print(f"{len(DATABASES)} databases, {sum(len(t) for _, t in DATABASES.values())} tables, "
          f"{total} columns, {len(READERS)} readers")


if __name__ == "__main__":
    main()
