"""Finds the change that closes each open read. Every option is run on a copy and judged by the result."""

import copy
import hashlib
import re
import time
from dataclasses import dataclass, replace
from datetime import date

from .case import Case, Files, load_case
from .review import Judge, Key, plural, short
from .sqlread import EVERYONE

SECONDS = 12


class StalePlan(Exception):
    pass


class TooSlow(Exception):
    pass


@dataclass
class Option:
    key: str
    title: str
    steps: list[tuple[str, str]]  # statement, why


def with_sql(case: Case, statements: list[str]) -> Case:
    ms = copy.deepcopy(case.ms)
    ms.run(";\n".join(statements), first_line=case.files.sql.count("\n") + 1)
    return replace(case, ms=ms)


def ident(name: str) -> str:
    return ".".join(p if re.fullmatch(r"[a-z_]\w*", p) else f"`{p}`" for p in name.split("."))


def quoted(names) -> str:
    return ", ".join(f"`{n}`" for n in names)


def text(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def tag_sql(expr: tuple) -> str:
    if expr[0] == "tag":
        call = "has_tag" if len(expr) == 2 else "has_tag_value"
        return f"{call}({', '.join(text(a) for a in expr[1:])})"
    if expr[0] == "not":
        return f"NOT ({tag_sql(expr[1])})"
    if expr[0] == "bool":
        return str(expr[1]).upper()
    return f"({tag_sql(expr[1])} {expr[0].upper()} {tag_sql(expr[2])})"


class Planner:
    def __init__(self, case: Case, product: str):
        self.start_case, self.case, self.product = case, case, product
        self.start = self.judge = Judge(case)
        self.tables = set(case.products[product])
        self.until = time.monotonic() + SECONDS

    def replay(self, statements: list[str]) -> Judge:
        if time.monotonic() > self.until:
            raise TooSlow
        return Judge(with_sql(self.case, statements))

    # Who must keep reading in clear

    def exempt(self, table: str, column: str, categories: frozenset[str]) -> list[str]:
        places = {table} | {t for t, _ in self.judge.below((table, column)) if self.case.ms.tables[t].kind == "view"}
        names = {a.grantee for t in places for a in self.case.approvals_for(t)
                 if a.active(self.case.as_of) and categories and categories <= a.categories}
        writers = self.judge.builders.get((table, column), set())
        names |= writers | {g for g, members in self.case.members.items() if members <= writers}
        return sorted(n for n in names if not (self.case.closure(n) - {n, EVERYONE}) & names)

    def member_test(self, names: list[str]) -> str:
        return " OR ".join(f"is_account_group_member({text(n)})" if self.case.is_group(n)
                           else f"session_user() = {text(n)}" for n in names)

    def new_function(self, schema: str, stem: str) -> str:
        name, n = f"{schema}.{stem}", 2
        while name in self.case.ms.functions:
            name, n = f"{schema}.{stem}_{n}", n + 1
        return name

    def mask_schema(self, table: str) -> str:
        """New mask functions go where the existing ones of the same catalog live."""
        catalog = table.split(".")[0]
        used = [f.rsplit(".", 1)[0] for f in self.case.ms.functions if f.startswith(catalog + ".")]
        return used[0] if used else table.rsplit(".", 1)[0]

    # The options for one column

    def options(self, table: str, column: str, categories: frozenset[str], opens: list[Key]) -> list[Option]:
        case, where = self.case, f"ALTER TABLE {ident(table)} ALTER COLUMN {ident(column)}"
        cell = case.ms.tables[table].columns[column]
        keep = self.exempt(table, column, categories)
        out: list[Option] = []
        tag = next(iter(categories)).lower() if len(categories) == 1 else None
        tagged = cell.tags.get("classification") == tag
        set_tag = (f"{where} SET TAGS ('classification' = {text(tag or '')})",
                   f"Carries the catalog's label for {column} into Unity Catalog.")
        policies = []
        if tag:
            state = case if tagged else with_sql(case, [set_tag[0]])
            policies = Judge(state).access.policies_for(state.ms.tables[table], column)
            if not tagged:
                out.append(Option("tag", "Tag the column and let the existing policies work", [set_tag]))
            for policy in policies:
                missing = [n for n in keep if not case.closure(n) & set(policy.exempt)]
                if missing:
                    when = f"\n  WHEN {tag_sql(policy.when)}" if policy.when else ""
                    sql = (f"CREATE OR REPLACE POLICY {ident(policy.name)} ON {policy.level.upper()} "
                           f"{ident(policy.on)}\n  COLUMN MASK {ident(policy.function)}\n  TO {quoted(policy.to)} "
                           f"EXCEPT {quoted([*policy.exempt, *missing])}\n  FOR TABLES{when} MATCH COLUMNS "
                           f"{tag_sql(policy.match)} AS col\n  ON COLUMN col")
                    out.append(Option("widen", f"Let {', '.join(missing)} past policy {policy.name}",
                                      [(sql, f"Takes {', '.join(missing)} out of {policy.name}.")]
                                      + ([] if tagged else [set_tag])))
                    break
            stem = f"{short(table)}_{column}"
            function = self.new_function(self.mask_schema(table), f"hide_{stem}")
            unless = f" EXCEPT {quoted(keep)}" if keep else ""
            taken = {name for on, name in case.ms.policies if on == table}
            name = next(n for n in (f"mask_{stem}", *(f"mask_{stem}_{i}" for i in range(2, 99))) if n not in taken)
            policy_sql = (f"CREATE POLICY {ident(name)} ON TABLE {ident(table)}\n  COLUMN MASK {ident(function)}\n"
                          f"  TO `{EVERYONE}`{unless}\n  FOR TABLES MATCH COLUMNS "
                          f"has_tag_value('classification', {text(tag)}) AS col\n  ON COLUMN col")
            out.append(Option("table_policy", "Add a policy for this one table", [
                (f"CREATE FUNCTION {ident(function)}(val {cell.type}) RETURNS {cell.type} RETURN NULL",
                 "The function that hides the value."),
                (policy_sql, f"Hides {column} from everyone{' except ' + ', '.join(keep) if keep else ''}."),
            ] + ([] if tagged else [set_tag])))
        body = f"CASE WHEN {self.member_test(keep)} THEN val ELSE NULL END" if keep else "NULL"
        allowed = f"Returns the value to {', '.join(keep)} and nothing to anyone else." if keep else "Hides the value."
        if cell.mask:
            sql = (f"CREATE OR REPLACE FUNCTION {ident(cell.mask)}(val {cell.type}) RETURNS {cell.type}\n"
                   f"  RETURN {body}")
            out.append(Option("rewrite", f"Rewrite the mask function {short(cell.mask)}", [(sql, allowed)]))
        else:
            function = self.new_function(self.mask_schema(table), f"mask_{short(table)}_{column}")
            steps = [(f"CREATE FUNCTION {ident(function)}(val {cell.type}) RETURNS {cell.type}\n  RETURN {body}", allowed),
                     (f"{where} SET MASK {ident(function)}", f"From here on {column} goes through that function.")]
            if tag and policies and tagged:
                steps.append((f"{where} UNSET TAGS ('classification')",
                              f"Takes the column out of policy {policies[0].name}, so only one mask is left."))
            elif tag and not policies and not tagged:
                steps.append(set_tag)
            out.append(Option("own_mask", "Set a mask on this column only", steps))
        return out + self.revokes(table, opens)

    def revokes(self, table: str, opens: list[Key]) -> list[Option]:
        """What a ticket usually asks for. Tried so the reader sees what it would do."""
        if not opens:
            return []
        direct, source = {}, {}
        for who, where, _ in opens:
            direct[f"REVOKE SELECT ON TABLE {ident(where)} FROM {quoted([who])}"] = "Takes the table grant away."
            for step in self.judge.access.grants_for(who, where)["SELECT"]:
                if not step.owner:
                    direct_sql = f"REVOKE {step.privilege} ON {step.level.upper()} {ident(step.on)} FROM " \
                                 f"{quoted([step.grantee])}"
                    source[direct_sql] = f"Undoes line {step.line}."
        return [Option("revoke_table", "Revoke SELECT on the table", list(direct.items())),
                Option("revoke_source", "Revoke SELECT where it was granted", list(source.items()))]

    # Judging an option

    def requests(self, judge: Judge, key: Key) -> str:
        ids = [a.id for a in judge.approvals(key[0], key[1])]
        return f"{key[0]} ({', '.join(ids)})" if ids else key[0]

    def say_open(self, judge: Judge, keys: set[Key]) -> list[str]:
        return [f"{who} reads {short(t)}.{c}" for who, t, c in judge.shown(keys)]

    def say_cut(self, before: Judge, after: Judge, keys: set[Key]) -> list[str]:
        out = []
        whole = {(w, t) for w, t, c in keys if c == "*"}
        for key in before.shown(keys):
            who, table, column = key
            if column == "*":
                out.append(f"{self.requests(before, key)} can no longer open {short(table)}")
            elif (who, table) not in whole:
                fails = after.access.column(who, table, column) == "error"
                out.append(f"{self.requests(before, key)} "
                           + (f"gets an error on {short(table)}, two masks meet" if fails
                              else f"no longer reads {short(table)}.{column} in clear"))
        return out

    def verdict(self, option: Option, target: tuple[str, str]) -> tuple[bool, str, Judge]:
        before, after = self.judge, self.replay([sql for sql, _ in option.steps])

        def on_target(keys: set[Key]) -> set[Key]:
            return {k for k in keys if k[2] != "*" and target in self.case.base_columns(k[1], k[2])}

        still = on_target(after.opens)
        opened, cut = after.opens - before.opens, before.served - after.served
        waiting = on_target(after.unmet) & before.unmet
        if still - opened:
            who = sorted({k[0] for k in after.shown(still)})
            said = f"Still open to {', '.join(who)}."
            if option.key == "revoke_table":
                k = after.shown(still)[0]
                steps = [s for s in after.access.grants_for(k[0], k[1])["SELECT"] if not s.owner]
                if steps:
                    s = steps[0]
                    said += (f" The right comes from line {s.line}, {s.privilege} on {s.level} {s.on} to {s.grantee}, "
                             "and a revoke lower down does not take it away.")
            elif option.key == "tag":
                said += " No policy covers this tag here."
            return False, said, after
        if opened:
            return False, f"Opens something else: {listed(self.say_open(after, opened))}.", after
        if cut:
            return False, f"Cuts approved readers: {listed(self.say_cut(before, after, cut))}.", after
        if waiting:
            who = sorted({self.requests(after, k) for k in after.shown(waiting)})
            return False, f"Approved in clear, still not served: {', '.join(who)}.", after
        closed = len(before.shown(before.opens)) - len(after.shown(after.opens))
        served = len(before.shown(before.unmet)) - len(after.shown(after.unmet))
        done = ([f"closes {plural(closed, 'open read')}"] if closed else []) + (
            [f"serves {plural(served, 'approval')}"] if served > 0 else [])
        return True, f"{' and '.join(done).capitalize() or 'Works'}. No approved reader loses anything.", after

    # The whole plan

    def build(self) -> dict:
        targets, chosen = [], []
        for table, column in self.targets():
            opens = [k for k in self.judge.shown(self.judge.opens)
                     if (table, column) in self.case.base_columns(k[1], k[2])]
            label = self.judge.labels.get((table, column))
            categories = label.categories if label else frozenset().union(
                *(self.judge.labels[(t, c)].categories for _, t, c in opens))
            tried, winner = [], None
            for option in self.options(table, column, categories, opens):
                ok, reason, _ = self.verdict(option, (table, column))
                tried.append({"key": option.key, "title": option.title, "ok": ok, "reason": reason,
                              "sql": [sql for sql, _ in option.steps]})
                if ok and winner is None:
                    winner = option
            targets.append({"table": table, "column": column, "categories": sorted(categories),
                            "chosen": winner.key if winner else None, "options": tried})
            if winner:
                chosen += winner.steps
                self.move(winner.steps)
        left = []
        for step in self.missing_grants():
            after = self.replay([step[0]])
            opened = after.opens - self.judge.opens
            if opened:
                left.append(f"{step[0]} is not in the plan. It would open: {listed(self.say_open(after, opened))}.")
            else:
                chosen.append(step)
                self.move([step])
        for step in self.unapproved_grants():
            if not self.judge.served - self.replay([step[0]]).served:
                chosen.append(step)
                self.move([step])
        end = self.judge
        left += [f"{s} and no option above is safe. A person has to decide."
                 for s in self.say_open(end, {k for k in end.opens if k[1] in self.tables})]
        left += [f"{self.requests(end, k)} still cannot read {short(k[1])}{'' if k[2] == '*' else '.' + k[2]} as approved."
                 for k in end.shown({k for k in end.unmet if k[1] in self.tables})]
        ends = sorted((a.expires, a.id) for t in self.tables for a in self.case.approvals_for(t)
                      if a.expires and a.active(self.case.as_of))
        return {"next_end": {"date": ends[0][0].isoformat(), "request": ends[0][1]} if ends else None,
                "product": self.product, "targets": targets, "steps": self.trace(chosen), "left": left,
                "open_now": self.count(self.start), "elsewhere": self.elsewhere(end)}

    def move(self, steps: list[tuple[str, str]]) -> None:
        self.case = with_sql(self.case, [sql for sql, _ in steps])
        self.judge = Judge(self.case)

    def count(self, judge: Judge) -> int:
        return sum(k[1] in self.tables for k in judge.shown(judge.opens))

    def elsewhere(self, end: Judge) -> int:
        def outside(judge: Judge) -> int:
            return sum(k[1] not in self.tables for k in judge.shown(judge.opens))
        return outside(self.start) - outside(end)

    def targets(self) -> list[tuple[str, str]]:
        wrong = [k for k in self.judge.shown(self.judge.opens | self.judge.unmet) if k[1] in self.tables and k[2] != "*"]
        found = set().union(*(self.case.base_columns(t, c) for _, t, c in wrong)) if wrong else set()
        order = [(t.name, c) for t in self.case.ms.tables.values() for c in t.columns]
        return [key for key in order if key in found]

    def missing_grants(self) -> list[tuple[str, str]]:
        """The narrowest grants that let an approved reader in."""
        out = {}
        for approval in self.case.approvals:
            if not approval.active(self.case.as_of):
                continue
            for table in self.case.products[self.product]:
                if approval not in self.case.approvals_for(table):
                    continue
                door = self.judge.access.read(approval.grantee, table)
                for privilege in door.missing:
                    place = {"USE CATALOG": f"CATALOG {ident(table.split('.')[0])}",
                             "USE SCHEMA": f"SCHEMA {ident(table.rsplit('.', 1)[0])}",
                             "SELECT": f"{'VIEW' if self.case.ms.tables[table].kind == 'view' else 'TABLE'} "
                                       f"{ident(table)}"}.get(privilege)
                    if place:
                        out[f"GRANT {privilege} ON {place} TO {quoted([approval.grantee])}"] = \
                            f"{approval.id} was approved, but {approval.grantee} could not get in."
        return list(out.items())

    def unapproved_grants(self) -> list[tuple[str, str]]:
        """Grants on this product's own tables to someone with no active approval."""
        out = []
        for (level, name, who, privilege), line in self.case.ms.grants.items():
            if level != "table" or name not in self.tables or privilege != "SELECT" or who == EVERYONE:
                continue
            if self.judge.approvals(who, name) or self.case.ms.tables[name].owner in self.case.closure(who):
                continue
            if any(a.active(self.case.as_of) for m in self.under(who) for a in self.judge.approvals(m, name)):
                continue
            out.append((f"REVOKE SELECT ON {self.case.ms.tables[name].kind.upper()} {ident(name)} FROM {quoted([who])}",
                        f"Line {line} has no active approval behind it."))
        return out

    def under(self, group: str) -> set[str]:
        return {p for p in self.case.principals if group in self.case.closure(p)}

    def trace(self, steps: list[tuple[str, str]]) -> list[dict]:
        """The state after every single step: Unity Catalog has no transaction around these statements."""
        out = []
        self.case, before = self.start_case, self.start
        for i, (sql, why) in enumerate(steps):
            now = self.replay([s for s, _ in steps[:i + 1]])
            out.append({"sql": sql, "why": why, "open": self.count(now),
                        "opened": self.say_open(now, now.opens - before.opens),
                        "cut": self.say_cut(before, now, before.served - now.served)})
        return out


def listed(items: list[str], most: int = 3) -> str:
    rest = len(items) - most
    return "; ".join(items[:most]) + (f"; and {rest} more" if rest > 0 else "")


def plan_id(files: Files, as_of: date, product: str) -> str:
    return hashlib.sha256(f"{as_of}\0{product}\0{files.model_dump_json()}".encode()).hexdigest()[:16]


def make_plan(case: Case, product: str) -> dict:
    if product not in case.products:
        raise KeyError(product)
    return {"id": plan_id(case.files, case.as_of, product), **Planner(case, product).build()}


def apply_plan(files: Files, as_of: date, product: str, reviewed: str, steps: int) -> Files:
    """Runs the first `steps` statements. A plan made for other files is refused."""
    if plan_id(files, as_of, product) != reviewed:
        raise StalePlan
    plan = make_plan(load_case(files, as_of), product)
    if not 1 <= steps <= len(plan["steps"]):
        raise ValueError(f"steps must be between 1 and {len(plan['steps'])}")
    done = "".join(s["sql"] + ";\n" for s in plan["steps"][:steps])
    ending = "" if files.sql.endswith("\n") else "\n"
    return files.model_copy(update={"sql": f"{files.sql}{ending}-- Applied for {' '.join(product.split())}, "
                                           f"{steps} of {len(plan['steps'])} steps\n{done}"})
