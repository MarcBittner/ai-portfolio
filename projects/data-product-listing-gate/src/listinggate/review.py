"""Compares what was approved in the catalog with what Unity Catalog lets people read."""

from .access import CLEAR, ERROR, MASKED, Access, Door
from .case import Approval, Case, Label
from .sqlread import EVERYONE

Key = tuple[str, str, str]  # who, table, column ("*" for opening the table at all)

STATE_TEXT = {
    "open": "In clear, not approved",
    "clear_ok": "In clear, approved",
    "builder": "In clear, builds it",
    "masked": "Masked",
    "want_clear": "Approved in clear, but masked",
    "error": "Read fails, two masks",
    "none": "No access",
    "reads": "Reads",
    "norequest": "Reads, no approval",
    "blocked": "Approved, but blocked",
}


def short(table: str) -> str:
    return table.rsplit(".", 1)[-1]


class Judge:
    """Every open read and every approval that works, for one state of the files."""

    def __init__(self, case: Case):
        self.case = case
        self.access = Access(case)
        self.labels: dict[tuple[str, str], Label] = {}
        self.builders: dict[tuple[str, str], set[str]] = {}
        children: dict[tuple[str, str], set[tuple[str, str]]] = {}
        for target, sources in case.lineage.items():
            for source in sources:
                children.setdefault(source, set()).add(target)
        self.children = children
        for table in case.ms.tables.values():
            for column in table.columns:
                label = case.label(table.name, column)
                if label:
                    self.labels[(table.name, column)] = label
        for key in self.labels:
            self.builders[key] = self._builders(key)
        self.opens: set[Key] = set()
        self.unmet: set[Key] = set()
        self.served: set[Key] = set()
        columns: dict[str, list[str]] = {}
        for table_name, column in self.labels:
            columns.setdefault(table_name, []).append(column)
        for table_name in case.ms.tables:
            for who in case.principals:
                self._judge(who, table_name, columns.get(table_name, []))

    def builds(self, who: str, key: tuple[str, str]) -> bool:
        """An owner, a member of an owning group, or a group that holds nothing but owners."""
        writers, members = self.builders[key], self.case.members.get(who)
        return bool(writers & self.access.closure(who)) or bool(members and members <= writers)

    def below(self, key: tuple[str, str]) -> set[tuple[str, str]]:
        """Everything built from this column, however far down."""
        seen, todo = set(), [key]
        while todo:
            for child in self.children.get(todo.pop(), ()):
                if child not in seen:
                    seen.add(child)
                    todo.append(child)
        return seen

    def _builders(self, key: tuple[str, str]) -> set[str]:
        """Who writes this table or a table made from this column: masking them would write masked values.

        Owning a view writes nothing, so it is no reason to read in clear.
        """
        base = self.case.base_columns(*key)
        tables = {t for t, _ in base.union(*(self.below(b) for b in base))}
        found = (self.case.ms.tables[t] for t in tables)
        return {t.owner for t in found if t.owner and t.kind == "table"}

    def approvals(self, who: str, table: str, active: bool = True) -> list[Approval]:
        me = self.access.closure(who)
        return [a for a in self.case.approvals_for(table)
                if a.grantee in me and (not active or a.active(self.case.as_of))]

    def allowed_clear(self, who: str, table: str) -> frozenset[str]:
        return frozenset().union(*(a.categories for a in self.approvals(who, table)))

    def _judge(self, who: str, table: str, columns: list[str]) -> None:
        door = self.access.read(who, table)
        approved = bool(self.approvals(who, table))
        if approved:
            (self.served if door.ok else self.unmet).add((who, table, "*"))
        if not door.ok:
            return
        clear = self.allowed_clear(who, table)
        for column in columns:
            state = self.access.column(who, table, column)
            may = self.labels[(table, column)].categories <= clear
            builds = self.builds(who, (table, column))
            key = (who, table, column)
            if state == CLEAR and not may and not builds:
                self.opens.add(key)
            if approved:
                fine = state != ERROR and (state == CLEAR or not may)
                (self.served if fine else self.unmet).add(key)
            elif builds and state == CLEAR:
                self.served.add(key)

    def only_holds_groups(self, who: str) -> bool:
        members = self.case.members.get(who)
        return bool(members) and all(m in self.case.members for m in members)

    def shown(self, keys: set[Key]) -> list[Key]:
        """One line per cause: a person is listed only when none of their groups explains it."""
        out = []
        for who, table, column in sorted(keys):
            if self.only_holds_groups(who):
                continue
            if not self.case.is_group(who) and any(
                    (g, table, column) in keys for g in self.access.closure(who) if g != who):
                continue
            out.append((who, table, column))
        return out

    # Words

    def membership(self, who: str, group: str) -> str:
        """The chain that makes `who` a member of `group`, as text; empty when it is the same name."""
        if group in (who, EVERYONE):
            return ""
        trail, todo = {who: None}, [who]
        while todo:
            at = todo.pop(0)
            for parent in sorted(self.case.parents.get(at, ())):
                if parent not in trail:
                    trail[parent] = at
                    todo.append(parent)
        chain, at = [], group
        while at is not None:
            chain.append(at)
            at = trail.get(at)
        chain.reverse()
        return f"{chain[0]} is in {', which is in '.join(chain[1:])}."

    def why_open_door(self, who: str, door: Door) -> list[str]:
        lines, told = [], set()
        for step in door.steps:
            chain = self.membership(who, step.grantee)
            if chain and chain not in told:
                told.add(chain)
                lines.append(chain)
            what = "owner of" if step.owner else f"GRANT {step.privilege} ON"
            lines.append(f"Line {step.line}: {what} {step.level.upper()} {step.on}"
                         + ("" if step.owner else f" TO {step.grantee}") + ".")
        return lines

    def paper(self, who: str, table: str, categories: frozenset[str]) -> str:
        """What the access requests say about this principal and this table."""
        every = self.approvals(who, table, active=False)
        if not every:
            return "No request on file."
        said = []
        for a in every:
            if not a.approved:
                said.append(f"{a.id} is {a.status or 'without a status'}, not approved")
            elif not a.active(self.case.as_of):
                said.append(f"{a.id} ended on {a.expires}")
            elif not categories or categories <= a.categories:
                said.append(f"{a.id} approves this" + (f" until {a.expires}" if a.expires else ""))
            elif a.categories:
                said.append(f"{a.id} approves {', '.join(sorted(a.categories))} in clear, "
                            f"not {', '.join(sorted(categories - a.categories))}")
            else:
                said.append(f"{a.id} approves masked values only")
        return ". ".join(said) + "."

    def combined(self, who: str, table: str) -> str:
        """For a person no single group explains: which groups work together."""
        if self.case.is_group(who):
            return ""
        parts = []
        for privilege, steps in self.access.grants_for(who, table).items():
            names = sorted({s.grantee for s in steps if s.grantee not in (who, EVERYONE)})
            if names:
                parts.append(f"{privilege} from {' or '.join(names)}")
        groups = {p.split(" from ")[1] for p in parts}
        return f"No single group opens this table. Together they do: {', '.join(parts)}. " if len(groups) > 1 else ""

    def why_mask(self, who: str, table_name: str, column: str) -> str:
        table = self.case.ms.tables[table_name]
        if table.kind == "view":
            below = sorted(self.case.base_columns(table_name, column))
            told = " ".join(self.why_mask(who, *source) for source in below)
            return f"The view reads {short(table.source)} with the rights of its owner {table.owner}. {told}"
        me = self.access.closure(who)
        out = []
        for p in self.access.policies_for(table, column):
            inside = sorted(me & set(p.exempt))
            if inside:
                out.append(f"Policy {p.name} (line {p.line}) leaves {', '.join(inside)} out.")
            elif me & set(p.to):
                out.append(f"Policy {p.name} (line {p.line}) applies {short(p.function)}.")
        cell = table.columns[column]
        if cell.mask:
            through = self.access.flow(self.case.ms.functions[cell.mask].expr, who)
            out.append(f"The mask {short(cell.mask)} on the column (line {cell.mask_line}) "
                       f"{'gives ' + who + ' the value' if through else 'hides the value from ' + who}.")
        if not out:
            tag = cell.tags.get("classification")
            tagged = f"is tagged {tag}, which no policy here covers" if tag else "has no classification tag, so no policy sees it"
            out.append(f"{short(table_name)}.{column} has no mask of its own and {tagged}.")
        return " ".join(out)


def owner_notes(judge: Judge, table_name: str) -> list[str]:
    """Policies below a view that would show the value if they were judged for the view's owner."""
    tables = judge.case.ms.tables
    view = above = tables[table_name]
    out = []
    while above.kind == "view" and tables[above.source].kind == "view":
        above = tables[above.source]
    if above.kind != "view" or not above.owner:
        return []
    for column in view.columns:
        if (table_name, column) not in judge.labels:
            continue
        for base, name in sorted(judge.case.base_columns(table_name, column)):
            for p in judge.access.policies_for(tables[base], name):
                me = judge.access.closure(above.owner)
                if not me & set(p.to) or me & set(p.exempt):
                    out.append(f"{short(table_name)}.{column} is protected by policy {p.name}, which does not apply to "
                               f"{above.owner}, the owner of the view. This review judges the policy for the person asking "
                               "(use_session_identity = true). If your metastore judges it for the owner, readers of the "
                               "view get the value in clear.")
    return out


def cell(judge: Judge, who: str, table: str, column: str) -> dict:
    door = judge.access.read(who, table)
    approved = bool(judge.approvals(who, table))
    label = judge.labels.get((table, column))
    categories = label.categories if label else frozenset()
    why = []
    if column == "*":
        owner, members = judge.case.ms.tables[table].owner, judge.case.members.get(who)
        if not door.ok:
            state = "blocked" if approved else "none"
        elif approved:
            state = "reads"
        else:
            state = "builder" if owner in judge.access.closure(who) or members == {owner} else "norequest"
    elif not door.ok:
        state = "blocked" if approved and categories <= judge.allowed_clear(who, table) else "none"
    else:
        seen = judge.access.column(who, table, column)
        may = categories <= judge.allowed_clear(who, table)
        if seen == ERROR:
            state = "error"
        elif seen == MASKED:
            state = "want_clear" if may else "masked"
        elif may:
            state = "clear_ok"
        else:
            state = "builder" if judge.builds(who, (table, column)) else "open"
    if door.ok:
        why += [judge.combined(who, table).strip()] if judge.combined(who, table) else []
        why += judge.why_open_door(who, door)
        if column != "*":
            why.append(judge.why_mask(who, table, column))
    else:
        why.append(f"Missing in Unity Catalog: {', '.join(door.missing)}.")
    return {"state": state, "text": "Builds it" if state == "builder" and column == "*" else STATE_TEXT[state],
            "table": table, "column": column, "paper": judge.paper(who, table, categories), "why": why}


def open_item(judge: Judge, key: Key) -> dict:
    who, table, column = key
    paper = judge.paper(who, table, judge.labels[(table, column)].categories)
    return {"who": who, "table": table, "column": column,
            "categories": sorted(judge.labels[(table, column)].categories),
            "reason": judge.combined(who, table) + paper}


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def review_product(judge: Judge, name: str) -> dict:
    case, tables = judge.case, judge.case.products[name]
    opens = [open_item(judge, k) for k in judge.shown(judge.opens) if k[1] in tables]
    blocked = []
    for who, table, column in judge.shown(judge.unmet):
        if table not in tables:
            continue
        door = judge.access.read(who, table)
        missing = door.missing if column == "*" else ["the value in clear" if judge.access.column(who, table, column)
                                                      == MASKED else "one mask, not two"]
        ids = [a.id for a in judge.approvals(who, table)]
        blocked.append({"who": who, "table": table, "column": column, "missing": missing, "requests": ids})
    labels = []
    for (table, column), label in judge.labels.items():
        if table in tables and label.source != "catalog":
            steward = next((case.catalog[s].steward for s in sorted(case.lineage.get((table, column), ()))
                            if s in case.catalog), "")
            labels.append({"table": table, "column": column, "categories": sorted(label.categories),
                           "source": label.source, "origin": label.origin, "steward": steward})

    columns = []
    for table in tables:
        columns.append({"table": table, "column": "*", "categories": [], "waiting": False})
        columns += [{"table": table, "column": c, "categories": sorted(judge.labels[(table, c)].categories),
                     "waiting": judge.labels[(table, c)].source != "catalog"}
                    for c in case.ms.tables[table].columns if (table, c) in judge.labels]
    alone = {k[0] for k in judge.shown(judge.opens | judge.unmet) if k[1] in tables and not case.is_group(k[0])}
    alone |= {a.grantee for t in tables for a in case.approvals_for(t)}
    people = []
    for who in case.principals:
        if judge.only_holds_groups(who) or not (case.is_group(who) or who in alone):
            continue
        cells = [cell(judge, who, c["table"], c["column"]) for c in columns]
        if any(c["state"] != "none" for c in cells):
            people.append({"who": who, "group": case.is_group(who), "cells": cells})
    order = ("open", "error", "blocked", "want_clear", "norequest")
    people.sort(key=lambda p: (min(order.index(c["state"]) if c["state"] in order else 9 for c in p["cells"]), p["who"]))

    notes = []
    uninvited = {p["who"] for p in people for c in p["cells"] if c["state"] == "norequest"}
    for p in people:
        for c in p["cells"]:
            if c["state"] == "norequest" and not any(o["who"] == p["who"] and o["table"] == c["table"] for o in opens):
                notes.append(f"{p['who']} reads {short(c['table'])} without an active approval. {c['paper']} "
                             "Protected columns are masked or absent.")
    for table in tables:
        notes += owner_notes(judge, table)
        unlisted = [c for c in case.ms.tables[table].columns
                    if (table, c) not in case.catalog and (table, c) not in judge.labels]
        if unlisted:
            notes.append(f"{short(table)}: no catalog row for {', '.join(unlisted)}. Treated as not sensitive.")
        for c, column in case.ms.tables[table].columns.items():
            label, tag = judge.labels.get((table, c)), column.tags.get("classification")
            if case.ms.tables[table].kind == "view" or not label or label.source != "catalog":
                if tag and tag != "none" and not label:
                    notes.append(f"{short(table)}.{c} is tagged {tag}, but the steward says it is not sensitive.")
                continue
            wanted = "/".join(sorted(label.categories))
            if (tag or "").upper() not in label.categories:
                extra = " Its own mask protects it." if column.mask else ""
                notes.append(f"{short(table)}.{c} is {wanted} in the catalog but "
                             f"{'tagged ' + tag if tag else 'has no tag'} in Unity Catalog.{extra}")

    if opens or labels:
        verdict = "hold"
    else:
        verdict = "fix" if blocked else "ready"
    leaked = {(o["table"], o["column"]) for o in opens}
    readers = {o["who"] for o in opens}
    if opens:
        groups = sum(case.is_group(w) for w in readers)
        said = [plural(groups, "group")] if groups else []
        said += [plural(len(readers) - groups, "person", "people")] if len(readers) > groups else []
        text = (f"Unity Catalog returns {plural(len(leaked), 'protected column')} in clear to {' and '.join(said)} "
                "without an approval for it.")
    elif labels:
        text = f"Nobody reads a protected column without approval, but {plural(len(labels), 'label')} still "\
               f"{'waits' if len(labels) == 1 else 'wait'} for the data steward."
    elif blocked:
        text = "No protected column is read without approval, but people with an approval cannot read what they were promised."
    else:
        text = "No protected column is read without approval, and every approval works."
        if uninvited:
            text += f" {plural(len(uninvited), 'reader')} without an approval still " \
                    f"{'opens' if len(uninvited) == 1 else 'open'} it. They see no protected value."
    if blocked and verdict == "hold":
        text += f" {plural(len({b['who'] for b in blocked}), 'approved reader')} cannot get in."
    return {"name": name, "tables": tables, "verdict": verdict, "text": text, "open": opens, "blocked": blocked,
            "labels": labels, "columns": columns, "rows": people, "notes": notes}


def review(case: Case) -> dict:
    judge = Judge(case)
    inside = {t for tables in case.products.values() for t in tables}
    return {
        "as_of": case.as_of.isoformat(),
        "products": [review_product(judge, name) for name in case.products],
        "outside": [open_item(judge, k) for k in judge.shown(judge.opens) if k[1] not in inside],
        "notes": case.notes + case.ms.notes,
    }
