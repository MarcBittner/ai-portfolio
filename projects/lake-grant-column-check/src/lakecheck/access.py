"""The effective access of every reader to every column, before and after a Terraform change.

`access(plan, grants, owners)` reads a plan in the JSON of `terraform show -json`, today's grants as
`aws lakeformation list-permissions` gives them, and the data owners' list. It changes nothing.
"""

import json
from dataclasses import dataclass, field
from fnmatch import fnmatchcase

READS, NAME, NOTHING, UNKNOWN = "reads", "name", "nothing", "unknown"
IAM_ALL = "IAM_ALLOWED_PRINCIPALS"
NEEDS_EVERY_COLUMN = {"INSERT", "ALTER", "DROP", "DELETE"}


@dataclass(frozen=True)
class Later:
    """A value Terraform only learns while applying."""

    address: str


@dataclass(frozen=True)
class Grant:
    principal: object
    permissions: object  # frozenset or Later
    kind: str  # tag, table, column-list, all-but, other
    database: object = None
    table: object = None
    columns: tuple = ()
    expression: tuple = ()  # ((key, values as written), ...)
    source: str = field(default="", compare=False)  # resource address, or "hand" for the console


@dataclass
class Path:
    """One way a reader gets at one column."""

    kind: str  # tag, table, column-list, all-but, iam-allowed, files
    source: str
    selects: object  # True, False or Later
    keys: tuple = ()  # for tag grants: (key, matched value, where it is set, several values, case differs)
    grant: Grant = None
    partial: bool = False

    @property
    def signature(self):
        return (self.kind, self.grant)


@dataclass
class Cell:
    status: str
    paths: list
    reason: str
    listed: bool = True
    unknown_from: str = ""


def overlay(value, unknown, address):
    if unknown is True:
        return Later(address)
    if isinstance(unknown, dict):
        value = dict(value or {})
        for key, part in unknown.items():
            new = overlay(value.get(key), part, address)
            if new is not None:
                value[key] = new
        return value
    if isinstance(unknown, list):
        value = list(value or [])
        value += [None] * (len(unknown) - len(value))
        return [overlay(v, unknown[i] if i < len(unknown) else False, address) for i, v in enumerate(value)]
    return value


TARGETS = ("lf_tag_policy", "table", "table_with_columns", "database", "lf_tag", "data_location",
           "data_cells_filter", "catalog_resource")


def written(module, prefix=""):
    """address -> the fields the Terraform configuration sets."""
    found = {prefix + r["address"]: set(r.get("expressions", {})) for r in module.get("resources", [])}
    for name, call in module.get("module_calls", {}).items():
        found.update(written(call.get("module", {}), f"{prefix}module.{name}."))
    return found


def only_written(unknown, fields, kind):
    """A real plan also marks what AWS fills in by itself as unknown; that is not part of the change."""
    if fields is None or (kind.startswith("aws_lakeformation_") and kind.endswith(("permissions", "lf_tags"))
                          and not fields.intersection(TARGETS)):
        return unknown

    def strip(value):
        if isinstance(value, dict):
            return {k: strip(v) for k, v in value.items() if k != "catalog_id"}
        return [strip(v) for v in value] if isinstance(value, list) else value

    return {k: strip(v) for k, v in unknown.items() if k in fields}


def resources(plan, when):
    """(address, type, values) of every resource, as it is today or after the change."""
    fields = written(plan.get("configuration", {}).get("root_module", {}))
    for change in plan.get("resource_changes", []):
        body = change["change"]
        values = body.get("before" if when == "before" else "after")
        if values is None or change.get("mode", "managed") != "managed":
            continue
        if when == "after":
            unknown = only_written(body.get("after_unknown") or {}, fields.get(change["address"].split("[")[0]),
                                   change["type"])
            values = overlay(values, unknown, change["address"])
        yield change["address"], change["type"], values


def block(values, name):
    found = values.get(name)
    if isinstance(found, Later):
        return found
    return found[0] if found else None


def everyone(principal):
    """The group of all principals of an account reaches whoever the IAMAllowedPrincipals group does."""
    return IAM_ALL if isinstance(principal, str) and principal.endswith(":IAMPrincipals") else principal


def grant_from_resource(address, values):
    permissions = values.get("permissions")
    if not isinstance(permissions, Later):
        permissions = [permissions] if permissions is None else permissions
        later = next((p for p in permissions if isinstance(p, Later)), None)
        permissions = later or frozenset("ALL" if p.upper() == "SUPER" else p.upper() for p in permissions if p)
    base = {"principal": everyone(values.get("principal")), "permissions": permissions, "source": address}
    cells = block(values, "data_cells_filter")
    if cells:
        # Data filters are not read, so what this opens on the table stays open to question.
        database, table = (Later(address),) * 2 if isinstance(cells, Later) else (
            cells.get("database_name"), cells.get("table_name"))
        return Grant(kind="table", database=database, table=table,
                     **{**base, "permissions": Later(f"{address} (a data filter, which is not read)")})
    policy, table, columns = (block(values, k) for k in ("lf_tag_policy", "table", "table_with_columns"))
    for found in (policy, table, columns):
        if isinstance(found, Later):
            return Grant(kind="table", database=found, table=found, **base)
    if policy:
        if isinstance(policy.get("resource_type"), str) and policy["resource_type"] != "TABLE":
            return Grant(kind="other", **base)
        expression = policy.get("expression")
        if isinstance(expression, Later):
            return Grant(kind="tag", expression=((expression, expression),), **base)
        return Grant(kind="tag", expression=tuple(
            (e.get("key"), frozen(e.get("values"))) for e in expression or []), **base)
    if table:
        name = None if table.get("wildcard") is True else table.get("name")
        return Grant(kind="table", database=table.get("database_name"), table=name, **base)
    if columns:
        names = columns.get("column_names")
        excluded = columns.get("excluded_column_names")
        all_but = columns.get("wildcard") is True or bool(excluded)
        chosen = excluded if all_but else names
        return Grant(kind="all-but" if all_but else "column-list", database=columns.get("database_name"),
                     table=columns.get("name"), columns=frozen(chosen), **base)
    return Grant(kind="other", **base)


def frozen(values):
    if isinstance(values, Later):
        return values
    later = next((v for v in values or [] if isinstance(v, Later)), None)
    return later or tuple(values or [])


def grant_from_listing(entry):
    resource = entry.get("Resource", {})
    base = {"principal": everyone(entry["Principal"]["DataLakePrincipalIdentifier"]), "source": "hand",
            "permissions": frozenset("ALL" if p.upper() == "SUPER" else p.upper() for p in entry["Permissions"])}
    if "LFTagPolicy" in resource:
        policy = resource["LFTagPolicy"]
        if policy.get("ResourceType", "TABLE") != "TABLE":
            return Grant(kind="other", **base)
        return Grant(kind="tag", expression=tuple(
            (e["TagKey"], tuple(e["TagValues"])) for e in policy["Expression"]), **base)
    if "DataCellsFilter" in resource:
        cells = resource["DataCellsFilter"]
        return Grant(kind="table", database=cells.get("DatabaseName"), table=cells.get("TableName"),
                     **{**base, "permissions": Later("a data filter grant, which is not read")})
    if "Table" in resource:
        table = resource["Table"]
        name = None if "TableWildcard" in table else table.get("Name")
        return Grant(kind="table", database=table["DatabaseName"], table=name, **base)
    if "TableWithColumns" in resource:
        table = resource["TableWithColumns"]
        all_but = "ColumnWildcard" in table
        chosen = table["ColumnWildcard"].get("ExcludedColumnNames", []) if all_but else table.get("ColumnNames", [])
        return Grant(kind="all-but" if all_but else "column-list", database=table["DatabaseName"],
                     table=table.get("Name"), columns=tuple(chosen), **base)
    return Grant(kind="other", **base)


class Lake:
    """One state of the lake: tables, tags, grants, settings and role policies."""

    def __init__(self, plan, listed, when):
        self.tables, self.tags, self.policies, self.grants = {}, {}, {}, []
        self.settings, self.created, self.floating = {}, set(), []
        found = list(resources(plan, when))
        actions = {c["address"]: c["change"]["actions"] for c in plan.get("resource_changes", [])}
        for address, kind, values in found:
            if kind == "aws_glue_catalog_table":
                self._table(address, values, when == "after" and actions.get(address) == ["create"])
            elif kind == "aws_lakeformation_resource_lf_tags":
                self._tags(address, values)
            elif kind == "aws_lakeformation_data_lake_settings":
                self.settings = values
            elif kind == "aws_iam_role_policy":
                self._policy(values)
        declared = [grant_from_resource(a, v) for a, k, v in found if k == "aws_lakeformation_permissions"]
        existing = [grant_from_listing(e) for e in listed]
        if when == "after":
            # What the change removes or replaces no longer stands, whatever today's list says.
            gone = [grant_from_resource(c["address"], c["change"]["before"])
                    for c in plan.get("resource_changes", [])
                    if c["type"] == "aws_lakeformation_permissions" and c["change"]["before"]
                    and c["change"]["actions"] != ["no-op"]]
            existing = [g for g in existing if g not in gone]
        for grant in declared + existing:
            if grant not in self.grants:
                self.grants.append(grant)

    def _table(self, address, values, created):
        name = (values.get("database_name"), values.get("name"))
        if any(isinstance(part, Later) for part in name):
            self.floating.append(address)
            return
        storage = block(values, "storage_descriptor")
        storage = {} if storage is None or isinstance(storage, Later) else storage
        columns = storage.get("columns")
        if isinstance(columns, Later) or any(isinstance(c.get("name"), Later) for c in columns or []):
            self.floating.append(address)
            columns = []
        self.tables[name] = {"location": storage.get("location"), "columns": [c["name"] for c in columns or []]}
        if created:
            self.created.add(name)

    def _tags(self, address, values):
        targets = []
        for kind in ("database", "table", "table_with_columns"):
            found = block(values, kind)
            if isinstance(found, Later):
                self.floating.append(address)
                return
            if not found:
                continue
            if kind == "database":
                targets = [(found.get("name"),)]
            elif kind == "table":
                targets = [(found.get("database_name"), found.get("name"))]
            else:
                names = found.get("column_names")
                if isinstance(names, Later) or names is None:
                    self.floating.append(address)
                    return
                targets = [(found.get("database_name"), found.get("name"), c) for c in names]
        tags = values.get("lf_tag")
        if isinstance(tags, Later) or any(isinstance(p, Later) for t in targets for p in t):
            self.floating.append(address)
            return
        for tag in tags or []:
            key, value = tag.get("key"), tag.get("value")
            if isinstance(key, Later):
                self.floating.append(address)
                continue
            for target in targets:
                self.tags.setdefault(target, {})[key.lower()] = value

    def _policy(self, values):
        role, document = values.get("role"), values.get("policy")
        if isinstance(role, Later):
            self.policies[None] = role
            return
        statements = document if isinstance(document, Later) else json.loads(document).get("Statement", [])
        if isinstance(statements, dict):
            statements = [statements]
        old = self.policies.get(role, [])
        if isinstance(statements, Later) or isinstance(old, Later):
            self.policies[role] = statements if isinstance(statements, Later) else old
        else:
            self.policies[role] = old + statements

    def effective_tags(self, database, table, column):
        """key -> (value, level it is set on). A lower level replaces only its own keys."""
        out = {}
        for level, target in (("database", (database,)), ("table", (database, table)),
                              ("column", (database, table, column))):
            for key, value in self.tags.get(target, {}).items():
                out[key] = (value, level)
        return out

    def may(self, role, action, resource):
        """Whether the role's own policy allows an action: True, False or Later."""
        if None in self.policies:
            return self.policies[None]
        statements = self.policies.get(role, [])
        if isinstance(statements, Later):
            return statements
        allowed = False
        for statement in statements:
            if "NotAction" in statement or "NotResource" in statement:
                return Later(f"aws_iam_role_policy.{role} (NotAction or NotResource)")
            actions, targets = (as_list(statement.get(k)) for k in ("Action", "Resource"))
            if not any(fnmatchcase(action.lower(), a.lower()) for a in actions):
                continue
            if not any(fnmatchcase(resource, t) for t in targets):
                continue
            if "Condition" in statement:
                return Later(f"aws_iam_role_policy.{role} (a condition)")
            if statement.get("Effect") == "Deny":
                return False
            allowed = True
        return allowed


def as_list(value):
    return value if isinstance(value, list) else [value or ""]


def role_of(principal):
    return principal.rsplit("/", 1)[-1] if isinstance(principal, str) else principal


def all_of(results):
    """AND over True, False and Later."""
    results = list(results)
    if any(r is False for r in results):
        return False
    return next((r for r in results if isinstance(r, Later)), True)


def match_tags(grant, tags):
    """Every key must match, any one of its values will do."""
    results, keys = [], []
    for key, values in grant.expression:
        if isinstance(key, Later) or isinstance(values, Later):
            results.append(key if isinstance(key, Later) else values)
            continue
        value, level = tags.get(key.lower(), (None, None))
        if isinstance(value, Later):
            results.append(value)
        elif value is None or value.lower() not in {v.lower() for v in values}:
            results.append(False)
        else:
            results.append(True)
            keys.append((key.lower(), value.lower(), level, len(values) > 1, value not in values))
    return all_of(results), tuple(keys)


def same_name(wanted, actual):
    if isinstance(wanted, Later):
        return wanted
    return wanted == actual


def covers(grant, lake, database, table, column):
    if grant.kind == "tag":
        found, keys = match_tags(grant, lake.effective_tags(database, table, column))
        # A tag whose target is not known yet could sit on any column.
        return (Later(lake.floating[0]), keys) if lake.floating else (found, keys)
    if grant.kind == "other":
        return False, ()
    parts = [same_name(grant.database, database)]
    if not (grant.kind == "table" and grant.table is None):
        parts.append(same_name(grant.table, table))
    if grant.kind in ("column-list", "all-but"):
        if isinstance(grant.columns, Later):
            parts.append(grant.columns)
        else:
            parts.append((column in grant.columns) == (grant.kind == "column-list"))
    return all_of(parts), ()


def table_paths(lake, role, database, table):
    """The grants that reach one table: column -> paths, and the permissions they leave."""
    columns = lake.tables[(database, table)]["columns"]
    paths, permissions = {c: [] for c in columns}, set()
    for grant in lake.grants:
        who = grant.principal
        if isinstance(who, Later):
            mine = who
        elif who == IAM_ALL:
            mine = lake.may(role, "glue:GetTable", f"arn:aws:glue:::table/{database}/{table}")
        else:
            mine = role_of(who) == role
        if mine is False:
            continue
        found = {c: covers(grant, lake, database, table, c) for c in columns}
        reached = [c for c in columns if found[c][0] is not False]
        if not reached:
            continue
        granted = grant.permissions
        partial = len(reached) < len(columns)
        if isinstance(granted, Later):
            selects, effective = granted, set()
        else:
            selects = bool(granted & {"SELECT", "ALL"})
            effective = set(granted)
            if partial and grant.kind == "tag":
                effective = ({"SELECT"} if selects else set()) | {"DESCRIBE"}
        permissions |= effective
        kind = "iam-allowed" if who == IAM_ALL else grant.kind
        for column in reached:
            match, keys = found[column]
            paths[column].append(Path(kind, grant.source, all_of([mine, match, selects]) if selects is not False
                                      else False, keys, grant, partial))
    return paths, permissions


def defaults_paths(lake, role, database, table):
    """A table this change creates takes the default grant still standing in the settings."""
    if (database, table) not in lake.created:
        return []
    for default in lake.settings.get("create_table_default_permissions") or []:
        if default.get("principal") == IAM_ALL and {"ALL", "SELECT"} & set(default.get("permissions") or []):
            may = lake.may(role, "glue:GetTable", f"arn:aws:glue:::table/{database}/{table}")
            if may is not False:
                grant = Grant(IAM_ALL, frozenset(default["permissions"]), "table", database, table)
                return [Path("iam-allowed", "aws_lakeformation_data_lake_settings", may, grant=grant)]
    return []


def files_path(lake, role, database, table):
    location = lake.tables[(database, table)]["location"]
    if isinstance(location, Later):
        return Path("files", location.address, location)
    if not location or not location.startswith("s3://"):
        return None
    may = lake.may(role, "s3:GetObject", "arn:aws:s3:::" + location[5:].rstrip("/") + "/part-0")
    if may is False:
        return None
    return Path("files", f"aws_iam_role_policy.{role}", may)


WHY = {
    "tag": "A grant by tag matches this column.",
    "table": "A grant names the whole table.",
    "column-list": "A grant names this column.",
    "all-but": "A grant names all columns but some, so this one is included.",
    "iam-allowed": "A grant to every principal of the account stands on the table, so the tags do not protect it.",
    "files": "The role's own policy may read the files in S3, which goes around Lake Formation.",
}


def decide(paths, listed, blocked=""):
    sure = [p for p in paths if p.selects is True]
    unsure = [p for p in paths if isinstance(p.selects, Later)]
    if sure:
        if not listed:
            return Cell(UNKNOWN, sure + unsure, "Not known: nobody has said whether this column is personal.", False)
        return Cell(READS, sure + unsure, WHY[sure[0].kind])
    if unsure:
        address = unsure[0].selects.address
        return Cell(UNKNOWN, unsure, f"Not known: {address} has a value that is only known when applied.",
                    listed, address)
    if blocked:
        return Cell(NOTHING, paths, blocked, listed)
    if paths:
        return Cell(NAME, paths, "A grant shows that the column exists, not what is in it.", listed)
    return Cell(NOTHING, [], "No grant reaches this column.", listed)


class State:
    def __init__(self, lake, owners):
        self.lake, self.owners = lake, owners
        self.cells, self._permissions = {}, {}
        self.held_back = set()  # (reader, table) where a reader that cannot hide columns is allowed only some
        for reader in owners["readers"]:
            for database, table in lake.tables:
                self._fill(reader, database, table)

    def _fill(self, reader, database, table):
        role, lake = reader["id"], self.lake
        name = f"{database}.{table}"
        paths, permissions = table_paths(lake, role, database, table)
        extra = defaults_paths(lake, role, database, table)
        for column in paths:
            paths[column] += extra
        self._permissions[(role, name)] = permissions
        direct = files_path(lake, role, database, table)
        blocked, waits = {}, None
        if reader.get("engine") == "full_table":
            # Such a reader fetches whole files, so AWS hands it access only if every column is allowed.
            setting = lake.settings.get("allow_full_table_external_data_access")
            open_anyway = any(p.kind == "iam-allowed" and p.selects is True for ps in paths.values() for p in ps)
            closed = [c for c, ps in paths.items() if not any(p.selects is not False for p in ps)]
            if not open_anyway:
                if isinstance(setting, Later):
                    waits = setting
                elif not setting and any(paths.values()):
                    blocked = "Full table access for outside engines is off, so this reader gets nothing."
                elif closed and len(closed) < len(paths):
                    self.held_back.add((role, name))
                    blocked = (f"This reader cannot hide columns and {len(closed)} of {len(paths)} are not "
                               "allowed, so it gets none of the table.")
        known = self.owners["columns"].get(name, {})
        for column, found in paths.items():
            if blocked:
                found = [p for p in found if p.selects is False]
            elif waits:
                found = [Path(p.kind, p.source, waits, p.keys, p.grant, p.partial) for p in found]
            if direct:
                found = [*found, direct]
            self.cells[(role, name, column)] = decide(found, column in known, blocked or "")

    def cell(self, reader, table, column):
        return self.cells.get((reader, table, column)) or Cell(NOTHING, [], "The column does not exist.")

    def permissions(self, reader, table):
        return self._permissions.get((reader, table), set())


def readers_in(lakes, owners):
    """The owners' readers, and any other role a grant or a change names."""
    known = {r["id"] for r in owners["readers"]}
    extra = []
    for lake in lakes:
        for grant in lake.grants:
            role = role_of(grant.principal)
            if isinstance(role, str) and role != IAM_ALL and role not in known:
                known.add(role)
                extra.append({"id": role, "label": role, "engine": "athena", "personal_ok": []})
    return [*owners["readers"], *extra]


def access(plan, grants, owners):
    listed = grants.get("PrincipalResourcePermissions", []) if grants else []
    lakes = {when: Lake(plan, listed, when) for when in ("before", "after")}
    owners = {**owners, "readers": readers_in(lakes.values(), owners)}
    return {when: State(lake, owners) for when, lake in lakes.items()} | {"readers": owners["readers"]}
