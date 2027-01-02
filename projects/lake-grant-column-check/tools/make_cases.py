"""Makes 96 changes with known answers: 64 with one planted fault, 32 clean but unusual.

Each answer is written from how the case was built, into its own file. Nothing here imports the checker.
Run: python tools/make_cases.py <seed> <name>
"""

import json
import random
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src" / "lakecheck" / "data" / "cases"
ROLE = "arn:aws:iam::111122223333:role/"
AREAS = ["orders", "fleet", "billing", "stores", "claims", "visits", "meters", "stock"]
TABLES = ["jobs", "calls", "items", "slips", "runs", "notes", "bills", "plans", "trips", "parts"]
PLAIN = ["opened_on", "status", "region", "amount", "code", "quantity", "priority", "channel", "batch"]
PRIVATE = ["holder_name", "phone", "email", "home_address", "birth_date", "iban", "signature"]
FAULTS = [1, 2, 3, 4] * 6 + [5, 6, 7, 8, 9, 10, 11, 12] * 5
CLEAN = ["allowed_role", "matches_nothing", "names_only", "listed_column"] * 8


class Case:
    def __init__(self, rng):
        self.rng = rng
        self.items, self.hand = {}, []
        area, other = rng.sample(AREAS, 2)
        self.db, self.area, self.other = f"{area}_db", area, other
        self.name = rng.choice(TABLES)
        self.table = f"{self.db}.{self.name}"
        self.private = rng.choice(PRIVATE)
        self.columns = ["id", *rng.sample(PLAIN, rng.randint(2, 5)), self.private]
        self.levels = {self.table: {c: "personal" if c == self.private else "internal" for c in self.columns}}
        self.readers = []
        self.who = self.reader("reader_" + str(rng.randint(10, 99)))
        self.put(("aws_lakeformation_data_lake_settings", "lake"), {"allow_full_table_external_data_access": True})
        self.put(("aws_glue_catalog_table", self.name), self.table_values(self.db, self.name, self.columns))
        self.db_tag(self.db, area)
        self.noise()

    # Resources are kept as [values today, values after the change].
    def put(self, key, values, when="both"):
        pair = self.items.setdefault(key, [None, None])
        if when in ("both", "today"):
            pair[0] = values
        if when in ("both", "change"):
            pair[1] = values

    def reader(self, role, engine="athena", personal_ok=(), policy=True):
        self.readers.append({"id": role, "label": role, "engine": engine, "personal_ok": list(personal_ok)})
        if policy:
            self.policy(role, "both")
        return role

    def policy(self, role, when, *extra):
        statements = [{"Effect": "Allow", "Action": ["glue:GetTable"], "Resource": "*"}, *extra]
        self.put(("aws_iam_role_policy", role), {"role": role, "policy": json.dumps({"Statement": statements})}, when)

    def table_values(self, db, name, columns):
        return {"database_name": db, "name": name, "storage_descriptor": [{
            "location": f"s3://case-lake/{db}/{name}/", "columns": [{"name": c, "type": "string"} for c in columns]}]}

    def db_tag(self, db, domain):
        self.put(("aws_lakeformation_resource_lf_tags", db), {"database": [{"name": db}], "lf_tag": [
            {"key": "domain", "value": domain}, {"key": "sensitivity", "value": "internal"}]})

    def column_tag(self, when="both", value="personal"):
        target = {"database_name": self.db, "name": self.name, "column_names": [self.private]}
        self.put(("aws_lakeformation_resource_lf_tags", "private"),
                 {"table_with_columns": [target], "lf_tag": [{"key": "sensitivity", "value": value}]}, when)

    def grant(self, role, when, permissions=("SELECT",), label="", **resource):
        key = ("aws_lakeformation_permissions", label or f"g{len(self.items)}")
        principal = role if role == "IAM_ALLOWED_PRINCIPALS" else ROLE + role
        self.put(key, {"principal": principal, "permissions": list(permissions), **resource}, when)
        return key

    def tags(self, role, when, permissions=("SELECT",), **expression):
        policy = {"resource_type": "TABLE", "expression": [
            {"key": k, "values": v.split()} for k, v in expression.items()]}
        return self.grant(role, when, permissions, lf_tag_policy=[policy])

    def by_name(self, role):
        self.hand.append({"Principal": {"DataLakePrincipalIdentifier": ROLE + role},
                          "Resource": {"Table": {"DatabaseName": self.db, "Name": self.name}},
                          "Permissions": ["SELECT"]})

    def noise(self):
        """An unrelated table with its own personal column, and an old grant nothing here touches."""
        db, name, private = f"{self.other}_db", self.rng.choice(TABLES), self.rng.choice(PRIVATE)
        self.put(("aws_glue_catalog_table", "side"), self.table_values(db, name, ["id", "label", private]))
        self.db_tag(db, self.other)
        self.levels[f"{db}.{name}"] = {"id": "internal", "label": "internal", private: "personal"}
        bystander = self.reader("bystander")
        self.hand.append({"Principal": {"DataLakePrincipalIdentifier": ROLE + bystander},
                          "Resource": {"Table": {"DatabaseName": db, "Name": name}}, "Permissions": ["SELECT"]})
        if self.rng.random() < 0.5:
            self.tags(self.reader("neighbour"), "both", domain=self.other, sensitivity="internal")

    def add_column(self, column, level=None):
        columns = [*self.columns, column]
        self.put(("aws_glue_catalog_table", self.name), self.table_values(self.db, self.name, columns), "change")
        if level:
            self.levels[self.table][column] = level

    def export(self, unknown):
        resources, changes = [], []
        for (kind, label), (old, new) in self.items.items():
            address = f"{kind}.{label}"
            if new is not None:
                resources.append({"address": address, "mode": "managed", "type": kind, "name": label, "values": new})
            actions = ["create"] if old is None else ["delete"] if new is None else ["no-op"] if old == new else [
                "update"]
            changes.append({"address": address, "type": kind, "name": label, "change": {
                "actions": actions, "before": old, "after": new, "after_unknown": unknown.get((kind, label), {})}})
        plan = {"format_version": "1.2", "planned_values": {"root_module": {"resources": resources}},
                "resource_changes": changes}
        grants = list(self.hand)
        for (kind, _), (old, _) in self.items.items():
            if kind == "aws_lakeformation_permissions" and old:
                grants.append(listing(old))
        owners = {"readers": self.readers, "columns": self.levels}
        return {"plan": plan, "grants": {"PrincipalResourcePermissions": grants}, "owners": owners}


def listing(values):
    if "lf_tag_policy" in values:
        target = {"LFTagPolicy": {"ResourceType": "TABLE", "Expression": [
            {"TagKey": e["key"], "TagValues": e["values"]} for e in values["lf_tag_policy"][0]["expression"]]}}
    else:
        block = values["table_with_columns"][0]
        target = {"TableWithColumns": {"DatabaseName": block["database_name"], "Name": block["name"]}}
        if block.get("excluded_column_names"):
            target["TableWithColumns"]["ColumnWildcard"] = {"ExcludedColumnNames": block["excluded_column_names"]}
        else:
            target["TableWithColumns"]["ColumnNames"] = block["column_names"]
    return {"Principal": {"DataLakePrincipalIdentifier": values["principal"]}, "Resource": target,
            "Permissions": values["permissions"]}


def plant(case, rule):
    """Builds one fault of the given rule. Returns (code, column, unknown values)."""
    who, private, area, unknown = case.who, case.private, case.area, {}
    if rule == 1:  # a tag on the table reaches down to every column, whatever their own other keys say
        case.column_tag()
        case.tags(who, "both", domain=case.other + "_shared")
        target = {"database_name": case.db, "name": case.name}
        case.put(("aws_lakeformation_resource_lf_tags", "moved"), {
            "table": [target], "lf_tag": [{"key": "domain", "value": case.other + "_shared"}]}, "change")
        return "inherited-tag", private, unknown
    if rule == 2:
        case.column_tag()
        case.tags(who, "change", domain=area, sensitivity="internal personal")
        return "several-values", private, unknown
    if rule == 3:
        case.by_name(who)
        case.column_tag("change")
        case.tags(who, "change", domain=area, sensitivity="internal")
        return "name-grant", private, unknown
    if rule == 4:
        case.column_tag()
        case.tags(who, "both", domain=area)
        case.tags(who, "change", domain=area, sensitivity="internal")
        return "older-grant", private, unknown
    if rule == 5:
        case.column_tag()
        case.tags(who, "change", ("ALL",), sensitivity="personal", domain=area)
        return "super-partial", private, unknown
    if rule == 6:
        bot = case.reader("outside_platform", engine="full_table")
        case.column_tag()
        case.tags(bot, "both", domain=area, sensitivity="internal")
        case.grant(bot, "change", table_with_columns=[{
            "database_name": case.db, "name": case.name, "column_names": [private]}])
        case.who = bot
        return "whole-table", private, unknown
    if rule == 7:
        case.column_tag()
        prefix = case.rng.choice([f"{case.db}/*", f"{case.db}/{case.name}/*", "*"])
        case.policy(who, "change", {"Effect": "Allow", "Action": case.rng.choice(["s3:GetObject", "s3:*"]),
                                    "Resource": f"arn:aws:s3:::case-lake/{prefix}"})
        return "files", private, unknown
    if rule == 8:
        case.column_tag()
        case.grant("IAM_ALLOWED_PRINCIPALS", "change", ("ALL",),
                   table=[{"database_name": case.db, "name": case.name}])
        return "iam-allowed", private, unknown
    if rule == 9:
        case.column_tag()
        case.tags(who, "both", domain=area, sensitivity="internal")
        added = "contact_" + case.rng.choice(["note", "text", "info"])
        case.add_column(added)
        return "not-in-owners", added, unknown
    if rule == 10:
        case.column_tag()
        case.grant(who, "both", table_with_columns=[{
            "database_name": case.db, "name": case.name, "wildcard": True, "excluded_column_names": [private]}])
        added = "second_" + private
        case.add_column(added, "personal")
        return "all-but-grant", added, unknown
    if rule == 11:
        case.column_tag(value=case.rng.choice(["Personal", "PERSONAL"]))
        case.tags(who, "change", sensitivity="personal", domain=area)
        return "value-case", private, unknown
    case.column_tag()
    key = case.tags(who, "change", domain=area)
    del case.items[key][1]["lf_tag_policy"][0]["expression"][0]["values"]
    unknown[key] = {"lf_tag_policy": [{"expression": [{"values": True}]}]}
    return "unknown-value", private, unknown


def unusual(case, kind):
    who, area = case.who, case.area
    case.column_tag()
    if kind == "allowed_role":
        payroll = case.reader("payroll_role", personal_ok=[case.table])
        case.grant(payroll, "change", table_with_columns=[{
            "database_name": case.db, "name": case.name, "column_names": case.columns}])
    elif kind == "matches_nothing":
        case.tags(who, "change", domain=f"{area}_archive {case.other}_archive")
    elif kind == "names_only":
        case.tags(who, "change", ("DESCRIBE",), domain=area)
    else:
        case.tags(who, "both", domain=area, sensitivity="internal")
        case.add_column("reviewed_on", "internal")
    return {}


def build(seed):
    rng = random.Random(seed)
    specs = [("fault", rule) for rule in FAULTS] + [("clean", kind) for kind in CLEAN]
    rng.shuffle(specs)
    cases, answers = [], {}
    for number, (sort, what) in enumerate(specs, 1):
        case, ident = Case(rng), f"case-{number:02d}"
        if sort == "fault":
            code, column, unknown = plant(case, what)
            answers[ident] = {"rule": what, "reader": case.who, "table": case.table, "column": column, "code": code}
        else:
            unknown = unusual(case, what)
            answers[ident] = {"clean": what}
        cases.append({"id": ident, **case.export(unknown)})
    return cases, answers


def main(seed, name):
    cases, answers = build(int(seed))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(cases, separators=(",", ":")) + "\n")
    (OUT / f"{name}_answers.json").write_text(json.dumps({"seed": int(seed), "answers": answers}, indent=1) + "\n")
    print(f"{len(cases)} cases written to {name}")


if __name__ == "__main__":
    main(*sys.argv[1:])
