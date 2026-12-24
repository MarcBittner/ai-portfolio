"""Who can read which column, and by which statement. Follows Unity Catalog's rules, not the catalog's wishes."""

from dataclasses import dataclass, field

from .case import Case
from .sqlread import Policy, Table, columns_in

CLEAR, MASKED, ERROR = "clear", "masked", "error"

# These give the value back readable. Anything unknown is treated the same way, to be on the safe side.
HIDES = {"sha", "sha1", "sha2", "md5", "hash", "xxhash64", "length", "char_length", "year", "mask", "aes_encrypt",
         "crc32"}
KEEPS_PART = {"left", "right"}
LONGEST_HARMLESS_PART = 4


@dataclass
class Step:
    privilege: str
    level: str
    on: str
    grantee: str
    line: int
    owner: bool = False


@dataclass
class Door:
    """Can this principal open the table, through which grants, or what is missing."""

    ok: bool
    steps: list[Step] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


class Access:
    def __init__(self, case: Case):
        self.case, self.ms = case, case.ms
        self._closure: dict[str, frozenset[str]] = {}
        self._door: dict[tuple[str, str], Door] = {}
        self._column: dict[tuple[str, str, str], str] = {}
        self._grants: dict[tuple[str, str], list[tuple[str, str, int]]] = {}
        for (level, name, principal, privilege), line in self.ms.grants.items():
            self._grants.setdefault((level, name), []).append((principal, privilege, line))
        self._policies: dict[tuple[str, str], list[Policy]] = {}

    def closure(self, principal: str) -> frozenset[str]:
        if principal not in self._closure:
            self._closure[principal] = self.case.closure(principal)
        return self._closure[principal]

    # Opening a table

    def find(self, principal: str, privilege: str, places: list[tuple[str, str]]) -> list[Step]:
        """Every grant that gives this privilege, the narrowest place last."""
        me = self.closure(principal)
        steps = []
        for level, name in places:
            for grantee, granted, line in self._grants.get((level, name), ()):
                if grantee in me and granted in (privilege, "ALL PRIVILEGES"):
                    steps.append(Step(granted, level, name, grantee, line))
        level, name = places[-1]
        owner, line = self.ms.owners.get((level, name), (None, 0))
        if owner in me:
            steps.append(Step(privilege, level, name, owner, line, owner=True))
        return steps

    def read(self, principal: str, table_name: str) -> Door:
        key = (principal, table_name)
        if key not in self._door:
            self._door[key] = self._read(principal, self.ms.tables[table_name])
        return self._door[key]

    def grants_for(self, principal: str, table_name: str) -> dict[str, list[Step]]:
        catalog, schema = ("catalog", table_name.split(".")[0]), ("schema", table_name.rsplit(".", 1)[0])
        return {
            "USE CATALOG": self.find(principal, "USE CATALOG", [catalog]),
            "USE SCHEMA": self.find(principal, "USE SCHEMA", [catalog, schema]),
            "SELECT": self.find(principal, "SELECT", [catalog, schema, ("table", table_name)]),
        }

    def _read(self, principal: str, table: Table) -> Door:
        found = self.grants_for(principal, table.name)
        door = Door(all(found.values()), [s[0] for s in found.values() if s], [p for p, s in found.items() if not s])
        if door.ok and table.kind == "view":
            # The view opens the table with its owner's rights; the reader needs none on the table.
            if table.owner is None:
                door = Door(False, door.steps, [f"an owner of the view who can read {table.source}"])
            elif not self.read(table.owner, table.source).ok:
                door = Door(False, door.steps, [f"SELECT on {table.source} for the view's owner {table.owner}"])
        return door

    # Reading a column

    def policies_for(self, table: Table, column: str) -> list[Policy]:
        """Policies whose place and tags cover the column, whoever is asking."""
        key = (table.name, column)
        if key not in self._policies:
            schema, catalog = table.name.rsplit(".", 1)[0], table.name.split(".")[0]
            tags = {**self.ms.tags.get(("catalog", catalog), {}), **self.ms.tags.get(("schema", schema), {}),
                    **table.tags}
            self._policies[key] = [
                p for p in self.ms.policies.values()
                if p.on in (table.name, schema, catalog) and table.kind == "table"
                and tag_test(p.match, table.columns[column].tags) and (p.when is None or tag_test(p.when, tags))
            ]
        return self._policies[key]

    def masks_on(self, principal: str, table: Table, column: str) -> list[str]:
        me = self.closure(principal)
        found = [p.function for p in self.policies_for(table, column) if me & set(p.to) and not me & set(p.exempt)]
        own = table.columns[column].mask
        return sorted(set(found + ([own] if own else [])))

    def column(self, principal: str, table_name: str, column: str) -> str:
        key = (principal, table_name, column)
        if key not in self._column:
            self._column[key] = self._column_state(principal, self.ms.tables[table_name], column)
        return self._column[key]

    def _column_state(self, principal: str, table: Table, column: str) -> str:
        if table.kind == "view":
            expr = table.items[column].expr
            below = {c: self.column(principal, table.source, c) for c in columns_in(expr)}
            if ERROR in below.values():
                return ERROR
            seen = self.flow(expr, principal)
            # Only what is sensitive below decides, so a unit number beside a masked name stays "masked".
            sensitive = {c for c in below if self.case.label(table.source, c)} or set(below)
            return CLEAR if any(below[c] == CLEAR for c in seen & sensitive) else MASKED
        masks = self.masks_on(principal, table, column)
        if not masks:
            return CLEAR
        if len(masks) > 1:
            return ERROR
        return CLEAR if self.flow(self.ms.functions[masks[0]].expr, principal) else MASKED

    def flow(self, expr: tuple, principal: str) -> set[str]:
        """The columns whose value comes out readable for this principal."""
        kind = expr[0]
        if kind == "column":
            return {expr[1]}
        if kind == "case":
            out: set[str] = set()
            for test, value in expr[1]:
                verdict = self.truth(test, principal)
                if verdict is not False:
                    out |= self.flow(value, principal)
                if verdict is True:
                    return out
            return out | self.flow(expr[2], principal)
        if kind == "call":
            name, args = expr[1], expr[2]
            if name in HIDES:
                return set()
            if name in KEEPS_PART and len(args) == 2 and args[1][0] == "number" and args[1][1] <= LONGEST_HARMLESS_PART:
                return set()
            if name in ("substr", "substring") and len(args) == 3 and args[2][0] == "number" \
                    and args[2][1] <= LONGEST_HARMLESS_PART:
                return set()
            return set().union(*(self.flow(a, principal) for a in args)) if args else set()
        if kind in ("null", "text", "number", "bool"):
            return set()
        return columns_in(expr)

    def truth(self, test: tuple, principal: str) -> bool | None:
        """True or False when the caller's identity decides it, None when the data does."""
        kind = test[0]
        if kind == "bool":
            return test[1]
        if kind == "not":
            inner = self.truth(test[1], principal)
            return None if inner is None else not inner
        if kind in ("and", "or"):
            a, b = self.truth(test[1], principal), self.truth(test[2], principal)
            stop = kind == "or"
            if stop in (a, b):
                return stop
            return None if None in (a, b) else not stop
        if kind == "call" and test[1] in ("is_account_group_member", "is_member") and len(test[2]) == 1 \
                and test[2][0][0] == "text":
            return test[2][0][1] in self.closure(principal)
        if kind in ("eq", "in"):
            who, values = test[1], [test[2]] if kind == "eq" else test[2]
            if who[0] == "text":
                who, values = values[0], [who]
            if who[0] == "call" and who[1] in ("current_user", "session_user", "user") \
                    and all(v[0] == "text" for v in values):
                return principal in {v[1] for v in values}
        return None


def tag_test(expr: tuple, tags: dict[str, str]) -> bool:
    kind = expr[0]
    if kind == "tag":
        return expr[1] in tags if len(expr) == 2 else tags.get(expr[1]) == expr[2]
    if kind == "not":
        return not tag_test(expr[1], tags)
    if kind == "bool":
        return expr[1]
    a, b = tag_test(expr[1], tags), tag_test(expr[2], tags)
    return a and b if kind == "and" else a or b
