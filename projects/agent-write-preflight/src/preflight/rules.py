"""The rule records of an export, sorted into what the form does and what the server does."""
from dataclasses import dataclass, field

from .conditions import parse
from .exportxml import Record, read_export
from .script import ScriptBook

READS = {
    "sys_ui_policy": "UI policies", "sys_ui_policy_action": "UI policy actions", "sys_data_policy2": "data policies",
    "sys_data_policy_rule": "data policy rules", "sys_script": "business rules",
    "sys_script_include": "script includes", "sys_security_acl": "access rules",
    "sys_security_acl_role": "roles of access rules", "sysevent_email_action": "notifications",
    "sys_dictionary": "fields", "sys_choice": "choices", "sys_db_object": "table inheritance",
}
FLOWS = {"sys_hub_flow": "Flow Designer flow", "sys_hub_flow_snapshot": "Flow Designer flow",
         "sys_hub_sub_flow": "subflow", "wf_workflow": "workflow", "wf_workflow_version": "workflow"}
# Used only where the export does not carry the table records themselves.
PARENTS = {t: "task" for t in ("incident", "problem", "change_request", "change_task", "sc_request", "sc_req_item",
                               "sc_task", "problem_task", "incident_task")} | {
    "cmdb_ci_server": "cmdb_ci_computer", "cmdb_ci_computer": "cmdb_ci_hardware", "cmdb_ci_hardware": "cmdb_ci",
    "cmdb_ci_linux_server": "cmdb_ci_server", "cmdb_ci_win_server": "cmdb_ci_server"}


@dataclass
class FormRule:
    """A UI policy or a data policy: a condition and what it does to fields."""
    kind: str
    name: str
    table: str
    inherit: bool
    condition: tuple
    query: str
    fields: list[tuple[str, str]]  # (field, "mandatory" | "read-only")
    soap: bool = True
    view: str = ""


@dataclass
class BusinessRule:
    sys_id: str
    name: str
    table: str
    when: str
    order: int
    ops: set[str]
    query: str
    condition: tuple
    condition_script: str
    script: str
    template: str
    aborts: bool
    needs_role: bool


@dataclass
class Notification:
    name: str
    table: str
    event: str
    ops: set[str]
    condition: tuple
    query: str
    recipient_fields: list[str]
    users: list[str]
    groups: list[str]
    parm1: bool
    parm2: bool
    subject: str = ""


@dataclass
class AccessRule:
    table: str
    field: str
    operation: str
    roles: set[str]
    scripted: bool


@dataclass
class RuleBook:
    ui: list[FormRule] = field(default_factory=list)
    data: list[FormRule] = field(default_factory=list)
    business: list[BusinessRule] = field(default_factory=list)
    notifications: list[Notification] = field(default_factory=list)
    access: list[AccessRule] = field(default_factory=list)
    mandatory: set = field(default_factory=set)
    read_only: set = field(default_factory=set)
    labels: dict = field(default_factory=dict)
    references: dict = field(default_factory=dict)
    choices: dict = field(default_factory=dict)
    parents: dict = field(default_factory=dict)
    event_scripts: dict = field(default_factory=dict)
    client_scripts: list = field(default_factory=list)
    unread: list[dict] = field(default_factory=list)
    ignored: dict = field(default_factory=dict)
    records: int = 0
    scripts: ScriptBook = None

    def lineage(self, table: str) -> list[str]:
        out = [table]
        while (up := self.parents.get(out[-1])) and up not in out:
            out.append(up)
        return out

    def related(self, table: str) -> set[str]:
        """The table, the tables it extends and the tables that extend it."""
        return set(self.lineage(table)) | {t for t in self.parents if table in self.lineage(t)}

    def label(self, table: str, name: str) -> str:
        return next((self.labels[t, name] for t in self.lineage(table) if (t, name) in self.labels), name)

    def reference(self, table: str, name: str) -> str:
        return next((self.references[t, name] for t in self.lineage(table) if (t, name) in self.references), "")

    def applies(self, rule: FormRule, table: str) -> bool:
        return rule.table == table or (rule.inherit and rule.table in self.lineage(table))

    def tables(self) -> set[str]:
        return ({r.table for r in self.ui + self.data + self.business + self.access + self.notifications}
                | {t for t, _ in self.labels}) - {""}


def _split(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def _int(value: str) -> int:
    try:
        return int(value or 100)
    except ValueError:
        return 100


def load(data: bytes, extra_scripts: dict[str, str] | None = None) -> RuleBook:
    records, problems = read_export(data)
    book = RuleBook(records=len(records), parents=dict(PARENTS))
    book.unread = [{"what": p, "why": "not readable", "line": None} for p in problems]
    by: dict[str, list[Record]] = {}
    for r in records:
        by.setdefault(r.table, []).append(r)
    includes = {r.get("name"): r.get("script") for r in by.get("sys_script_include", []) if r.on("active", "true")}
    includes.update(extra_scripts or {})
    book.scripts = ScriptBook(includes)

    tables = {r.sys_id: r.get("name") for r in by.get("sys_db_object", [])}
    for r in by.get("sys_db_object", []):
        parent = tables.get(r.get("super_class")) or r.display.get("super_class", "")
        if parent:
            book.parents[r.get("name")] = parent
    for r in by.get("sys_dictionary", []):
        key = (r.get("name"), r.get("element"))
        if not key[1] or not r.on("active", "true"):
            continue
        book.labels[key] = r.get("column_label") or key[1]
        if r.get("reference"):
            book.references[key] = r.get("reference")
        if r.on("mandatory"):
            book.mandatory.add(key)
        if r.on("read_only"):
            book.read_only.add(key)
    for r in by.get("sys_choice", []):
        if not r.on("inactive") and r.get("value"):
            book.choices.setdefault((r.get("name"), r.get("element")), []).append((r.get("value"), r.get("label")))
    _form_rules(book, by)
    _server_rules(book, by)
    _not_read(book, by)
    return book


def _form_rules(book: RuleBook, by: dict) -> None:
    for source, child, link, target, table_field in (
            ("sys_ui_policy", "sys_ui_policy_action", "ui_policy", book.ui, "table"),
            ("sys_data_policy2", "sys_data_policy_rule", "sys_data_policy", book.data, "model_table")):
        for r in by.get(source, []):
            if not r.on("active", "true"):
                continue
            name = r.get("short_description") or r.sys_id
            if source == "sys_ui_policy" and r.on("run_scripts"):
                book.unread.append({"what": f"UI policy '{name}' also runs a script on the form", "line": None,
                                    "why": "form scripts are not read", "table": r.get("table")})
            fields = []
            for a in by.get(child, []):
                if a.get(link) == r.sys_id:
                    fields += [(a.get("field"), "mandatory")] if a.get("mandatory") == "true" else []
                    fields += [(a.get("field"), "read-only")] if a.get("disabled") == "true" else []
            query = r.get("conditions")
            view = "" if r.on("global", "true") else r.display.get("view") or r.get("view")
            target.append(FormRule("UI policy" if target is book.ui else "data policy", name, r.get(table_field),
                                   r.on("inherit"), parse(query), query, fields, r.on("apply_soap", "true"), view))


def _server_rules(book: RuleBook, by: dict) -> None:
    for r in by.get("sys_script", []):
        if not r.on("active", "true"):
            continue
        name = r.get("name") or r.sys_id
        if r.get("when") == "before_display" or r.get("when") == "display":
            continue
        if r.on("action_query"):
            book.ignored["before-query rules"] = book.ignored.get("before-query rules", 0) + 1
        ops = {op for op in ("insert", "update", "delete") if r.on(f"action_{op}")}
        if ops:
            book.business.append(BusinessRule(
                r.sys_id, name, r.get("collection"), r.get("when") or "after", _int(r.get("order")), ops,
                r.get("filter_condition"), parse(r.get("filter_condition")), r.get("condition").strip(),
                r.get("script") if r.on("advanced", "true") else "", r.get("template"), r.on("abort_action"),
                bool(r.get("role_conditions"))))
    book.business.sort(key=lambda b: (b.order, b.name, b.sys_id))
    for r in by.get("sysevent_email_action", []):
        if not r.on("active", "true"):
            continue
        event = r.get("event_name") if r.get("generation_type") == "event" else ""
        ops = set() if event else {op for op in ("insert", "update") if r.on(f"action_{op}")}
        book.notifications.append(Notification(
            r.get("name") or r.sys_id, r.get("collection"), event, ops, parse(r.get("condition")), r.get("condition"),
            _split(r.get("recipient_fields")), _split(r.get("recipient_users")), _split(r.get("recipient_groups")),
            r.on("event_parm_1"), r.on("event_parm_2"), r.get("subject")))
    for r in by.get("sysevent_script_action", []):
        if r.on("active", "true"):
            book.event_scripts.setdefault(r.get("event_name"), []).append(r.get("name") or r.sys_id)
    roles: dict = {}
    for r in by.get("sys_security_acl_role", []):
        roles.setdefault(r.get("sys_security_acl"), set()).add(r.display.get("sys_user_role") or r.get("sys_user_role"))
    for r in by.get("sys_security_acl", []):
        if not r.on("active", "true") or (r.get("type") or "record") != "record":
            continue
        table, _, column = r.get("name").partition(".")
        # An unpacked script template is present on every access rule; only text in it makes the rule scripted.
        scripted = bool(r.get("script").strip() or r.get("condition").strip())
        book.access.append(AccessRule(table, column, r.get("operation"), roles.get(r.sys_id, set()), scripted))


def _not_read(book: RuleBook, by: dict) -> None:
    for table, what in FLOWS.items():
        for r in by.get(table, []):
            book.unread.append({"what": f"{what} '{r.get('name') or r.sys_id}'", "line": None, "table": "*",
                                "why": "flows are not read; it may run on any of these writes"})
    for r in by.get("sys_script_client", []):
        if r.on("active", "true"):
            book.unread.append({"what": f"Client script '{r.get('name')}'", "line": None, "table": r.get("table"),
                                "why": "it runs on the form only, so the agent skips it, and its code is not read"})
    scripted = [a for a in book.access if a.scripted]
    for a in scripted:
        book.unread.append({"what": f"Access rule {a.table}{'.' + a.field if a.field else ''} ({a.operation})",
                            "line": None, "table": a.table, "why": "it decides by a script or condition"})
    read = set(READS) | set(FLOWS) | {"sys_script_client", "sysevent_script_action"}
    for table, rows in by.items():
        if table not in read:
            book.ignored[table] = len(rows)
