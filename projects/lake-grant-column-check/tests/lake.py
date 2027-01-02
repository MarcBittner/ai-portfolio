"""Builds small plans in Terraform's JSON format for the rule tests."""

import json

from lakecheck.access import access

ROLE = "arn:aws:iam::111122223333:role/"


def res(kind, name, values, actions=("no-op",), unknown=None, before="same"):
    old = None if "create" in actions else (values if before == "same" else before)
    return {"address": f"{kind}.{name}", "type": kind, "name": name, "values": values,
            "change": {"actions": list(actions), "before": old, "after": values, "after_unknown": unknown or {}}}


def plan(*resources):
    return {"format_version": "1.2",
            "planned_values": {"root_module": {"resources": [
                {k: r[k] for k in ("address", "type", "name", "values")} | {"mode": "managed"}
                for r in resources if r["change"]["after"] is not None]}},
            "resource_changes": [{k: r[k] for k in ("address", "type", "name", "change")} for r in resources]}


def table(db, name, columns, **kw):
    return res("aws_glue_catalog_table", f"{db}_{name}", {
        "database_name": db, "name": name,
        "storage_descriptor": [{"location": f"s3://lake/{db}/{name}/",
                                "columns": [{"name": c, "type": "string"} for c in columns.split()]}]}, **kw)


def db_tags(db, **tags):
    return res("aws_lakeformation_resource_lf_tags", db,
               {"database": [{"name": db}], "lf_tag": [{"key": k, "value": v} for k, v in tags.items()]})


def table_tags(db, name, actions=("no-op",), **tags):
    return res("aws_lakeformation_resource_lf_tags", f"{db}_{name}",
               {"table": [{"database_name": db, "name": name}],
                "lf_tag": [{"key": k, "value": v} for k, v in tags.items()]}, actions=actions)


def column_tags(db, name, columns, actions=("no-op",), **tags):
    return res("aws_lakeformation_resource_lf_tags", f"{db}_{name}_{columns.replace(' ', '_')}",
               {"table_with_columns": [{"database_name": db, "name": name, "column_names": columns.split()}],
                "lf_tag": [{"key": k, "value": v} for k, v in tags.items()]}, actions=actions)


def tag_grant(role, permissions=("SELECT",), name=None, actions=("no-op",), **expression):
    return res("aws_lakeformation_permissions", name or f"tag_{role}_{'_'.join(expression)}", {
        "principal": ROLE + role, "permissions": list(permissions),
        "lf_tag_policy": [{"resource_type": "TABLE", "expression": [
            {"key": k, "values": v.split()} for k, v in expression.items()]}]}, actions=actions)


def name_grant(role, db, name, permissions=("SELECT",), actions=("no-op",)):
    return res("aws_lakeformation_permissions", f"name_{role}_{db}_{name}", {
        "principal": ROLE + role, "permissions": list(permissions),
        "table": [{"database_name": db, "name": name}]}, actions=actions)


def all_but_grant(role, db, name, excluded):
    return res("aws_lakeformation_permissions", f"but_{role}", {
        "principal": ROLE + role, "permissions": ["SELECT"],
        "table_with_columns": [{"database_name": db, "name": name, "wildcard": True,
                                "excluded_column_names": excluded.split()}]})


def settings(full_table=True):
    return res("aws_lakeformation_data_lake_settings", "lake",
               {"allow_full_table_external_data_access": full_table})


def policy(role, *statements):
    base = {"Effect": "Allow", "Action": ["glue:GetTable"], "Resource": "*"}
    return res("aws_iam_role_policy", role,
               {"role": role, "policy": json.dumps({"Statement": [base, *statements]})})


def owners(readers, columns):
    """readers: {'r': 'athena'}; columns: {'db.t': 'a b c!'} where ! is personal."""
    return {"readers": [{"id": r, "label": r, "engine": e, "personal_ok": []} for r, e in readers.items()],
            "columns": {t: {c.rstrip("!"): "personal" if c.endswith("!") else "internal" for c in text.split()}
                        for t, text in columns.items()}}


def run(resources, who, grants=()):
    return access(plan(*resources), {"PrincipalResourcePermissions": list(grants)}, who)
