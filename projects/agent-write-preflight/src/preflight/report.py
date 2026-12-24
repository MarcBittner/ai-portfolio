"""Compares what the form asks of a person with what the server asks of an agent, and writes the repair."""
import copy
import hashlib
import time

from .conditions import DEPENDS, NO, TRUE, YES, atoms, conj, evaluate, implies, text
from .rules import READS, FormRule, RuleBook, load
from .script import Text
from .tools import Tool, read_tools
from .walk import Effect, Unread, Walk

READY, GATE, STOP = "ready", "needs a gate", "do not connect"
CONFIRM = "confirm on your instance: only community answers say that the API enforces it"
NO_RULE = "the export holds none, so nothing about this write was checked"
LIMITS = {"max_records": 25, "approve_records_over": 5, "approve_people_over": 5,
          "approve_calls_to_other_systems": True}
IGNORES = ["rules that are not in your export, the product's own rules included",
           "Flow Designer flows and workflows: listed as \"could not read\" when the export holds them",
           "client scripts and scripts in UI policies", "access rules that decide by a script or condition",
           "before-query rules", "rights of scoped apps", "code of plugins and store apps outside the export",
           "default values of fields",
           "import sets, scheduled jobs and assignment rules"]


def check(update_set: bytes, tools: bytes, roles: list[str], extra_scripts: dict | None = None,
          bindings: dict | None = None) -> dict:
    start = time.perf_counter()
    book = load(update_set, extra_scripts)
    found = read_tools(tools, book, bindings)
    return build(book, found, roles, hashlib.sha256(update_set).hexdigest(), start)


def build(book: RuleBook, tools: list[Tool], roles: list[str], digest: str = "", start: float | None = None) -> dict:
    start = start or time.perf_counter()
    rows = [tool_report(book, t, roles) for t in tools]
    beyond = sum(bool(r["skipped"]) for r in rows)
    writers = [r["verdict"] for r in rows]
    plural = f"{len(rows)} tool" + ("" if len(rows) == 1 else "s")
    return {
        "headline": f"{beyond} of {plural} can do something your people are not allowed to do on the form",
        "tools": rows, "unread": book.unread, "ignored": [{"what": k, "count": n} for k, n in book.ignored.items()],
        "access": spare_access(book, tools, roles), "roles": roles,
        "reads": {"records": list(READS.values()), "ignores": IGNORES},
        "files": {"tools": {"tools": [r["definition"] for r in rows]},
                  "gate": {"version": 1, "made_from_sha256": digest, "tools": {r["name"]: r["gate"] for r in rows}},
                  "data_policies": data_policies(rows)},
        "verdicts": {v: writers.count(v) for v in (READY, GATE, STOP)},
        "measured": measured(book) | {"ms": round((time.perf_counter() - start) * 1000, 1)},
    }


def tool_report(book: RuleBook, tool: Tool, roles: list[str]) -> dict:
    skipped, covered, limits, effects, unread = [], [], [], [], []
    if tool.guessed:
        unread.append(Unread(tool.guessed, "name it in _meta.preflight or in a bindings file", blocking=not tool.table))
    if tool.operation != "read":
        if tool.table:
            skipped, covered = compare_form(book, tool, roles)
            limits = value_limits(book, tool)
            walk = Walk(book)
            cur, prev = tool.rows()
            walk.write(tool.table, tool.operation, cur, prev, True)
            walk.finish()
            effects, lost = list(walk.effects.values()), list(walk.unread.values())
            unread = lost + unread
            if not has_rules(book, tool.table):
                unread.append(Unread(f"Rules for table {tool.table}", NO_RULE))
            for item in book.unread:
                if item.get("table", "*") in book.related(tool.table) | {"*"}:
                    unread.append(Unread(item["what"], item["why"], blocking=False))
    unread.sort(key=lambda u: not u.blocking)
    locked = [s for s in skipped if s["form"] == "read-only" and tool.always(s["field"])]
    outward = [e for e in effects if e.kind not in ("field", "abort")]
    if any(u.why == NO_RULE for u in unread):
        verdict, why = STOP, f"The export holds no rule for table {tool.table}, so this write was not checked"
    elif any(u.blocking for u in unread):
        verdict, why = STOP, "A part of what this write sets off could not be read"
    elif locked:
        verdict, why = STOP, f"It always sends '{locked[0]['label']}', which the form keeps from people"
    elif skipped or limits or outward or unread:
        verdict = GATE
        why = "It can skip a rule of the form" if skipped else "It sets off more than its own record" if outward else \
            "The form offers a fixed list where the tool takes any text" if limits else "Something needs a look first"
    else:
        verdict, why = READY, "It only reads" if tool.operation == "read" else \
            "Each form rule found in the export also holds on the server, and nothing else was found"
    row = {"name": tool.name, "description": tool.description, "table": tool.table, "operation": tool.operation,
           "verdict": verdict, "why": why, "skipped": skipped, "covered": covered, "limits": limits,
           "effects": [effect_json(book, e, effects) for e in effects if not e.policy],
           "unread": [vars(u) for u in unread], "sets_off": summary(book, [e for e in effects if e.kind != "abort"])}
    row["definition"], row["binding"] = stricter(book, tool, row)
    row["gate"] = gate_entry(tool, row)
    return row


def has_rules(book: RuleBook, table: str) -> bool:
    """An export that says nothing about a table cannot clear a write to it."""
    lineage = book.lineage(table)
    return any(r.table in lineage for r in [*book.business, *book.access, *book.notifications]) \
        or any(book.applies(p, table) for p in [*book.ui, *book.data])


# --- form against server
def compare_form(book: RuleBook, tool: Tool, roles: list[str]) -> tuple[list, list]:
    cur, prev = tool.rows()
    insert = tool.operation == "insert"
    rules = [(p, f, what) for p in book.ui if book.applies(p, tool.table) for f, what in p.fields]
    for kind, fields in (("mandatory", book.mandatory), ("read-only", book.read_only)):
        rules += [(FormRule("dictionary", "Field definition", t, True, TRUE, "", []), f, kind)
                  for t, f in sorted(fields) if t in book.lineage(tool.table)]
    skipped, covered = {}, []
    for policy, name, what in rules:
        when = evaluate(policy.condition, cur, prev, None, insert)
        sends = name in tool.writes()
        if when == NO or (what == "read-only" and not sends):
            continue
        label = book.label(tool.table, name)
        row = {"field": name, "label": label, "form": what, "rule": policy.name, "kind": policy.kind, "when": when,
               "condition": text(policy.condition), "query": policy.query, "view": policy.view}
        if what == "mandatory" and tool.never_empty(name):
            covered.append(row | {"server": "The tool always sends it"})
            continue
        if not insert and not {name, *(a[1] for a in atoms(policy.condition) if a[0] == "atom")} & set(tool.writes()):
            covered.append(row | {"server": "Not touched: the tool changes neither this field nor its condition"})
            continue
        enforced, notes = server_side(book, tool, policy, name, what, roles)
        if enforced:
            covered.append(row | {"server": enforced})
            continue
        if what == "read-only":
            agent = "The API accepts it"
        elif not sends:
            agent = "The tool has no such input: always left out"
        else:
            agent = "The tool may leave it empty" if tool.always(name) else "The tool may leave it out"
        if (name, what) in skipped:
            old = skipped[name, what]
            old["when"] = YES if YES in (when, old["when"]) else DEPENDS
            old["also"].append({"rule": policy.name, "query": policy.query, "when": when})
        else:
            skipped[name, what] = row | {"agent": agent, "notes": notes, "also": []}
    return list(skipped.values()), covered


def server_side(book: RuleBook, tool: Tool, policy: FormRule, name: str, what: str,
                roles: list[str]) -> tuple[str, list[str]]:
    """What enforces this on the server for every write the form rule holds for. Otherwise the notes on near misses."""
    cur, _ = tool.rows()
    notes = []
    for p in book.data:
        if book.applies(p, tool.table) and (name, what) in p.fields:
            if not implies(policy.condition, p.condition, cur):
                notes.append(f"Data policy '{p.name}' covers it only when {text(p.condition)}")
            elif not p.soap:
                notes.append(f"Data policy '{p.name}' is switched off for SOAP: check on your instance whether it "
                             "holds for REST")
            else:
                return f"Data policy '{p.name}'", []
    if what == "mandatory" and any((t, name) in book.mandatory for t in book.lineage(tool.table)):
        return f"The field definition says mandatory ({CONFIRM})", []
    if what == "read-only" and roles and "admin" not in roles:
        rules = [a for a in book.access if a.table in book.lineage(tool.table) and a.field == name
                 and a.operation == "write"]
        if rules and all(a.roles and not a.roles & set(roles) and not a.scripted for a in rules):
            return "An access rule: the account has none of its roles", []
    broken = conj([policy.condition, ("atom", name, "ISEMPTY" if what == "mandatory" else "CHANGES", "", "cur")])
    for rule in book.business:
        if rule.when != "before" or tool.operation not in rule.ops or rule.needs_role \
                or rule.table not in [*book.lineage(tool.table), "global"]:
            continue
        for stop in stop_conditions(book, rule):
            if implies(broken, stop, cur):
                return f"Before rule '{rule.name}' stops the write", []
    return "", notes


def stop_conditions(book: RuleBook, rule) -> list[tuple]:
    """The conditions under which a before rule stops the write, one for each place that does."""
    extra = []
    if rule.condition_script:
        steps = book.scripts.read(rule.name, rule.condition_script, expression=True)
        extra = [s.data["tree"] for s in steps if s.kind == "answer"] or [("unknown", "condition script")]
    out = [conj([rule.condition, *extra])] if rule.aborts else []
    steps = book.scripts.read(rule.name, rule.script)
    trees: dict[int, tuple] = {}
    for s in steps:
        if s.kind == "check":
            tree = s.data["tree"]
            trees[s.data["id"]] = ("not", trees[tree[1]]) if tree[0] == "negated" else \
                ("unknown", "record search") if tree[0] == "rows" else tree
        elif s.kind == "abort":
            out.append(conj([rule.condition, *extra, *(trees[g] for g in s.guards)]))
    return out


def value_limits(book: RuleBook, tool: Tool) -> list[dict]:
    out = []
    for prop, name in tool.fields.items():
        choices = next((book.choices[t, name] for t in book.lineage(tool.table) if (t, name) in book.choices), None)
        spec = tool.properties[prop]
        if choices and not spec.get("enum") and "const" not in spec:
            out.append({"field": name, "property": prop, "label": book.label(tool.table, name),
                        "values": [v for v, _ in choices], "labels": [label or v for v, label in choices]})
    return out


# --- words
def effect_json(book: RuleBook, e: Effect, effects: list[Effect]) -> dict:
    return {"kind": e.kind, "table": e.table, "name": e.name, "rule": e.rule, "script": e.script, "line": e.line,
            "code": e.code, "each": e.each, "chain": list(e.chain), "sets": e.sets, "to": e.to,
            "field": e.name if e.kind == "field" else "", "words": effect_words(book, e, effects)}


def for_each(e: Effect, effects: list[Effect]) -> bool:
    return any(o.each and o.chain and o.chain == e.chain[:-1] for o in effects)


def effect_words(book: RuleBook, e: Effect, effects: list[Effect]) -> str:
    table = e.table.replace("_", " ")
    if e.kind in ("update", "delete"):
        verb = "Changes" if e.kind == "update" else "Deletes"
        what = f"every {table} record" if e.each else f"a {table} record"
        sets = ", ".join(f"{book.label(e.table, k)} = {v}" for k, v in e.sets.items() if not k.startswith("__"))
        where = f" where {e.where}" if e.where else ""
        return f"{verb} {what}{where}" + (f". Sets {sets}" if sets and e.kind == "update" else "")
    if e.kind == "insert":
        return f"Creates a {table} record"
    if e.kind == "email":
        sure = " for each of them" if for_each(e, effects) else "" if e.certain else ", depending on the record"
        return f"Sends '{e.name}' to {e.to or 'nobody named in the export'}{sure}"
    if e.kind == "rest":
        return f"Calls another system: {e.name}"
    if e.kind == "field":
        return f"Also sets {book.label(e.table, e.name)} to {e.sets.get(e.name)} on the same record"
    if e.kind == "abort":
        return f"May be stopped by '{e.name}'" + (f" when {e.where}" if e.where else "")
    return f"{e.message or e.kind}"


def summary(book: RuleBook, effects: list[Effect]) -> list[str]:
    out = []
    for e in effects:
        table = e.table.replace("_", " ")
        closes = e.sets.get("active") == "false"
        words = {"update": f"{'closes' if closes else 'changes'} {'other ' if e.sys_id is None else ''}{table} records",
                 "insert": f"creates {table} records", "delete": f"deletes {table} records",
                 "email": f"sends '{e.name}'" + (" for each of them" if for_each(e, effects) else ""),
                 "rest": f"calls {e.name}", "field": f"sets {book.label(e.table, e.name)} on the same record",
                 "loop": "saves its own record again"}[e.kind]
        if words not in out:
            out.append(words)
    return out


# --- what the account may do
def spare_access(book: RuleBook, tools: list[Tool], roles: list[str]) -> list[dict]:
    needed = {({"insert": "create", "update": "write"}[t.operation], t.table, f) for t in tools
              if t.table and t.operation != "read" for f in ["", *t.writes()]}
    out = []
    for a in book.access:
        if a.operation not in ("create", "write", "delete") or not roles:
            continue
        open_to = "admin" in roles or not a.roles or a.roles & set(roles)
        used = (a.operation, a.table, a.field) in needed or (a.field == "*" and any(
            n[0] == a.operation and n[1] == a.table for n in needed))
        if open_to and not used:
            out.append({"table": a.table, "field": a.field, "operation": a.operation, "scripted": a.scripted,
                        "through": sorted(a.roles & set(roles)) or (["admin"] if "admin" in roles else ["everyone"])})
    return out


# --- the repair
def stricter(book: RuleBook, tool: Tool, row: dict) -> tuple[dict, dict]:
    """The repaired definition, and what each of its inputs writes."""
    raw = copy.deepcopy(tool.raw)
    if tool.operation == "read" or not tool.table:
        return raw, {}
    schema = raw.setdefault("input_schema" if tool.claude else "inputSchema", {"type": "object"})
    properties, required = schema.setdefault("properties", {}), list(schema.get("required") or [])
    fields = dict(tool.fields)
    for s in row["skipped"]:
        prop = tool.property_for(s["field"])
        if s["form"] == "read-only":
            if prop:
                properties.pop(prop, None)
                fields.pop(prop, None)
                required = [r for r in required if r != prop]
            continue
        if prop is None:
            prop = s["field"]
            fields[prop] = prop
            properties[prop] = {"type": "string", "description": s["label"]}
        spec = properties[prop]
        if spec.get("type", "string") == "string" and not spec.get("enum"):
            spec["minLength"] = 1
        if s["when"] == YES and prop not in required:
            required.append(prop)
        elif s["when"] == DEPENDS:
            spec["description"] = f"{spec.get('description', s['label'])}. Needed when {s['condition']}".lstrip(". ")
    for limit in row["limits"]:
        if limit["property"] in properties:
            properties[limit["property"]]["enum"] = limit["values"]
            properties[limit["property"]].pop("minLength", None)
    schema["required"], schema["additionalProperties"] = required, False
    keep = {p: f for p, f in fields.items() if p != f}
    fixed = {k: v for k, v in tool.fixed.items()
             if not any(s["field"] == k and s["form"] == "read-only" for s in row["skipped"])}
    binding = {"table": tool.table, "operation": tool.operation} | ({"lookup": tool.lookup} if tool.lookup else {}) \
        | ({"fields": keep} if keep else {}) | ({"set": fixed} if fixed else {})
    if tool.claude:
        raw.pop("preflight", None)
    else:
        raw["_meta"] = (raw.get("_meta") or {}) | {"preflight": binding}
    return raw, binding


def gate_entry(tool: Tool, row: dict) -> dict:
    if tool.operation == "read":
        return {"connect": row["verdict"] != STOP, "table": tool.table, "operation": "read", "lookup": tool.lookup,
                "fields": tool.fields, "set": {}}

    binding = {"fields": {}, "set": {}} | row["binding"]

    def rules(kind: str) -> list[dict]:
        return [{"field": s["field"], "property": tool.property_for(s["field"]) or s["field"], "when": r["query"],
                 "rule": r["rule"]} for s in row["skipped"] if s["form"] == kind for r in [s, *s["also"]]]
    return {"connect": row["verdict"] != STOP, "why": row["why"], "table": tool.table, "operation": tool.operation,
            "lookup": tool.lookup, "fields": binding["fields"], "set": binding["set"],
            "required": rules("mandatory"), "locked": rules("read-only"),
            "allowed_values": {v["property"]: v["values"] for v in row["limits"]}, **LIMITS}


def data_policies(rows: list[dict]) -> list[dict]:
    out: dict = {}
    for row in rows:
        for s in row["skipped"]:
            for r in [s, *s["also"]]:
                key = (row["table"], r["rule"], r["query"])
                entry = out.setdefault(key, {"table": row["table"], "short_description": r["rule"],
                                             "conditions": r["query"], "apply_soap": True, "fields": [], "tools": []})
                rule = {"field": s["field"], "mandatory": s["form"] == "mandatory",
                        "read_only": s["form"] == "read-only"}
                if rule not in entry["fields"]:
                    entry["fields"].append(rule)
                if row["name"] not in entry["tools"]:
                    entry["tools"].append(row["name"])
    for entry in out.values():
        if "javascript:" in entry["conditions"]:
            entry["note"] = "The condition runs a script. Test it on a development instance before you rely on it"
    return list(out.values())


# --- measured
def measured(book: RuleBook) -> dict:
    scripts, clear = 0, 0
    for rule in book.business:
        for source, expression in ((rule.condition_script, True), (rule.script, False)):
            if source.strip():
                scripts += 1
                clear += understood(book.scripts.read(rule.name, source, expression))
    for name in book.scripts.includes:
        scripts += 1
        clear += understood(book.scripts.read_include(name))
    return {"records": book.records, "scripts": scripts, "understood": clear,
            "share": round(100 * clear / scripts) if scripts else 100}


def understood(steps: list) -> bool:
    for s in steps:
        if s.kind == "unread":
            return False
        named = s.data["name"] if s.kind == "event" else s.data["rec"].table if s.kind in ("query", "write") else None
        if isinstance(named, Text) and any(p[0] == "any" for alt in named.alts for p in alt):
            return False
    return True
