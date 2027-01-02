"""What a pull request changes: findings, the answer to the request, and one sentence on top."""

from lakecheck.access import IAM_ALL, READS, UNKNOWN, access, role_of

CODES = {
    "not-in-owners": "The column is new to the owners' list: nobody has said whether it is personal.",
    "unknown-value": "A value is only known when the change is applied.",
    "files": "The role may read the files in S3 directly.",
    "iam-allowed": "Super for IAMAllowedPrincipals stands on the table.",
    "all-but-grant": "A grant of all columns but some takes in this one.",
    "column-grant": "A grant names this column.",
    "name-grant": "A grant by name still opens it. Tags do not take that away.",
    "whole-table": "Every column is now allowed, so a reader that cannot hide columns gets the whole table.",
    "tag-removed": "The column lost its own tag and now takes the value set above it.",
    "inherited-tag": "A tag set higher up reaches down to this column.",
    "value-case": "Tag values match whatever their capital letters.",
    "super-partial": "Super on a partial match still leaves SELECT.",
    "several-values": "The grant lists several values, and any one of them is enough.",
    "older-grant": "An older grant by tag still applies. A new grant takes nothing away.",
    "tag-grant": "A grant by tag matches it.",
}


def grants_added(before, after):
    return [g for g in after.lake.grants if g not in before.lake.grants]


def touched_by(before, after, reader, table, column):
    """Whether the change gives this reader a grant on the table, or alters this column's tags."""
    database, name = table.split(".", 1)
    old = before.lake.effective_tags(database, name, column)
    new = after.lake.effective_tags(database, name, column)
    if {k: v for k, (v, _) in old.items()} != {k: v for k, (v, _) in new.items()}:
        return True
    added = grants_added(before, after)
    return any(p.grant in added for (role, t, _), cell in after.cells.items()
               if role == reader and t == table for p in cell.paths)


def reason_code(before, after, reader, table, column, cell):
    if cell.status == UNKNOWN:
        return "not-in-owners" if not cell.listed else "unknown-value"
    old = before.cell(reader["id"], table, column)
    known = {p.signature for p in old.paths if p.selects is True}
    new = [p for p in cell.paths if p.selects is True and p.signature not in known]
    order = ("files", "iam-allowed")
    path = sorted(new or [p for p in cell.paths if p.selects is True],
                  key=lambda p: order.index(p.kind) if p.kind in order else len(order))[0]
    if path.kind in order:
        return path.kind
    database, name = table.split(".", 1)
    if reader.get("engine") == "full_table" and old.status != READS:
        partial_before = any(p.selects is True for (role, t, _), c in before.cells.items()
                             if role == reader["id"] and t == table for p in c.paths) or any(
            p.selects is False and p.grant for (role, t, _), c in before.cells.items()
            if role == reader["id"] and t == table for p in c.paths)
        if partial_before:
            return "whole-table"
    if path.kind != "tag":
        return {"all-but": "all-but-grant", "column-list": "column-grant", "table": "name-grant"}[path.kind]
    was = before.lake.effective_tags(database, name, column)
    now = after.lake.effective_tags(database, name, column)
    for key, _, level, _, _ in path.keys:
        if key in was and was[key][1] == "column" and level != "column":
            return "tag-removed"
    for key, value, level, _, _ in path.keys:
        changed = key not in was or str(was[key][0]).lower() != value
        if level != "column" and changed and column in before_columns(before, database, name) and key in now:
            return "inherited-tag"
    if any(case for *_, case in path.keys):
        return "value-case"
    if path.partial and "ALL" in path.grant.permissions:
        return "super-partial"
    if any(several for _, _, _, several, _ in path.keys):
        return "several-values"
    return "tag-grant" if new else "older-grant"


def before_columns(before, database, table):
    return before.lake.tables.get((database, table), {}).get("columns", [])


def findings(result, owners):
    before, after = result["before"], result["after"]
    levels = owners["columns"]
    out = []
    for reader in result["readers"]:
        role, fine = reader["id"], reader.get("personal_ok", [])
        for (who, table, column), cell in after.cells.items():
            if who != role or cell.status not in (READS, UNKNOWN):
                continue
            old = before.cell(role, table, column).status
            if cell.status == UNKNOWN:
                if old == UNKNOWN:
                    continue
            else:
                if levels.get(table, {}).get(column) != "personal" or "*" in fine or table in fine:
                    continue
                if old == READS and not touched_by(before, after, role, table, column):
                    continue
            code = reason_code(before, after, reader, table, column, cell)
            source = next((p.source for p in cell.paths), "")
            reason = cell.reason if cell.status == UNKNOWN else CODES[code]
            out.append({"reader": role, "table": table, "column": column, "status": cell.status,
                        "code": code, "reason": reason, "source": source, "was": old})
    return out


def request_answer(result, owners):
    """What the asking reader gets, if this change is the one that grants it."""
    request = owners.get("request")
    if not request:
        return None
    before, after = result["before"], result["after"]
    role = request["reader"]
    added = grants_added(before, after)
    if not any(role_of(g.principal) == role or g.principal == IAM_ALL for g in added):
        return None
    reads = [(t, c) for (who, t, c), cell in after.cells.items() if who == role and cell.status == READS]
    got = [c for c in request["needed"] if any(t in request["tables"] and col == c for t, col in reads)]
    personal = sorted({(t, c) for t, c in reads if owners["columns"].get(t, {}).get(c) == "personal"})
    extra = sorted({t for t, _ in reads if t not in request["tables"]})
    return {"reader": role, "label": request["label"], "needed": len(request["needed"]), "got": len(got),
            "personal": [f"{t}.{c}" for t, c in personal], "extra_tables": extra,
            "table": next((t for t in reversed(request["tables"]) if any(t == r for r, _ in reads)),
                          request["tables"][0])}


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def verdict(found, request):
    unknown = [f for f in found if f["status"] == UNKNOWN]
    if unknown:
        if any(f["code"] == "not-in-owners" for f in unknown):
            columns = {(f["table"], f["column"]) for f in unknown if f["code"] == "not-in-owners"}
            return "wait", f"Wait: nobody has said whether {plural(len(columns), 'new column')} is personal."
        return "wait", "Wait: part of this change is only known when it is applied."
    if request:
        label, personal, extra = request["label"], len(request["personal"]), len(request["extra_tables"])
        more = f" It also gets {plural(extra, 'table')} nobody asked for." if extra else ""
        if request["got"] < request["needed"]:
            also = f", and it gets {plural(extra, 'table')} nobody asked for" if extra else ""
            return "stop", f"Do not merge: the platform cannot read the {label} it asked for{also}."
        if personal:
            return "stop", (f"Do not merge: the platform gets the table, and with it "
                            f"{plural(personal, 'personal column')}.{more}")
        if extra:
            return "stop", f"Do not merge: the platform gets the table.{more}"
    if found:
        columns = {(f["table"], f["column"]) for f in found}
        return "stop", (f"Do not merge: {plural(len(columns), 'personal column')} would be open to readers "
                        "who should not see them.")
    if request:
        return "ready", (f"Ready to merge: the platform gets the {request['needed']} columns it needs, "
                         "no personal column and no other table.")
    return "ready", "Ready to merge: no reader gets a personal column it should not see."


def review(plan, grants, owners):
    result = access(plan, grants, owners)
    found = findings(result, owners)
    request = request_answer(result, owners)
    state, sentence = verdict(found, request)
    return {"state": state, "sentence": sentence, "findings": found, "request": request, "access": result}
