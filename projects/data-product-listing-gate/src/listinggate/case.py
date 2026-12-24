"""The five files of one review, read into one case. The date is an input, so a review can be repeated."""

import csv
import io
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field

from .sqlread import EVERYONE, SQL_FILE, Metastore, Unreadable, columns_in, read_sql

SAMPLES = Path(__file__).parent / "samples"
MAX_CHARS = 200_000
MAX_PRINCIPALS = 300
MAX_COLUMNS = 1500
# Readers times tables and protected columns: what one small machine can work through and send.
MAX_CELLS = 15_000

HEADERS = {
    "groups.csv": ["group", "member"],
    "column_lineage.csv": ["source_table_full_name", "source_column_name", "target_table_full_name",
                           "target_column_name"],
    "catalog_columns.csv": ["data_product", "table", "column", "category", "status", "steward"],
    "access_requests.csv": ["request_id", "asset", "grantee", "clear_categories", "status", "expires", "purpose"],
}


class Files(BaseModel):
    sql: str = Field(max_length=MAX_CHARS)
    groups: str = Field(max_length=MAX_CHARS)
    lineage: str = Field(max_length=MAX_CHARS)
    columns: str = Field(max_length=MAX_CHARS)
    requests: str = Field(max_length=MAX_CHARS)


@dataclass
class CatalogRow:
    product: str
    table: str
    column: str
    categories: frozenset[str]
    accepted: bool
    steward: str
    line: int


@dataclass
class Approval:
    id: str
    asset: str
    grantee: str
    categories: frozenset[str]
    approved: bool
    status: str
    expires: date | None
    purpose: str
    line: int

    def active(self, today: date) -> bool:
        return self.approved and (self.expires is None or self.expires >= today)


@dataclass
class Label:
    categories: frozenset[str]
    source: str  # catalog, lineage, tag, candidate
    origin: str


@dataclass
class Case:
    files: Files
    as_of: date
    ms: Metastore
    parents: dict[str, set[str]]
    members: dict[str, set[str]]
    lineage: dict[tuple[str, str], set[tuple[str, str]]]
    catalog: dict[tuple[str, str], CatalogRow]
    products: dict[str, list[str]]
    approvals: list[Approval]
    notes: list[str] = field(default_factory=list)
    _labels: dict[tuple[str, str], Label] | None = field(default=None, init=False)
    _approvals: dict[str, list[Approval]] = field(default_factory=dict, init=False)

    def base_columns(self, table: str, column: str) -> set[tuple[str, str]]:
        """The table columns behind a view column. A mask can only be set there."""
        seen, todo, out = set(), [(table, column)], set()
        while todo:
            key = todo.pop()
            if key in seen:
                continue
            seen.add(key)
            if self.ms.tables[key[0]].kind == "table":
                out.add(key)
                continue
            sources = self.lineage.get(key, set())
            todo += [s for s in sources if self.label(*s)] or sources
        return out

    @property
    def principals(self) -> list[str]:
        found = {p for (_, _, p, _) in self.ms.grants} | {t.owner for t in self.ms.tables.values() if t.owner}
        found |= {a.grantee for a in self.approvals} | set(self.members)
        for group in self.members.values():
            found |= group
        return sorted(found)

    def is_group(self, principal: str) -> bool:
        if principal in self.members or principal == EVERYONE:
            return True
        return principal not in self.parents

    def closure(self, principal: str) -> frozenset[str]:
        seen, todo = {principal, EVERYONE}, [principal]
        while todo:
            for parent in self.parents.get(todo.pop(), ()):
                if parent not in seen:
                    seen.add(parent)
                    todo.append(parent)
        return frozenset(seen)

    def products_of(self, table: str) -> list[str]:
        return [name for name, tables in self.products.items() if table in tables]

    def approvals_for(self, table: str) -> list[Approval]:
        if table not in self._approvals:
            assets = {table, *self.products_of(table)}
            self._approvals[table] = [a for a in self.approvals if a.asset in assets]
        return self._approvals[table]

    def label(self, table: str, column: str) -> Label | None:
        """What the column holds: the steward's word first, else what flows into it, else its tag."""
        if self._labels is None:
            self._labels = self._find_labels()
        return self._labels.get((table, column))

    def _find_labels(self) -> dict[tuple[str, str], Label]:
        labels = {k: Label(r.categories, "catalog", r.steward) for k, r in self.catalog.items()
                  if r.accepted and r.categories}
        settled = {k for k, r in self.catalog.items() if r.accepted}
        children: dict[tuple[str, str], list[tuple[str, str]]] = {}
        for target, sources in self.lineage.items():
            for source in sources:
                children.setdefault(source, []).append(target)

        def flow(todo: list[tuple[str, str]]) -> None:
            while todo:
                source = todo.pop()
                for child in children.get(source, ()):
                    if child in settled:
                        continue
                    old = labels.get(child)
                    carried = old.categories if old and old.source == "lineage" else frozenset()
                    if not labels[source].categories <= carried:
                        labels[child] = Label(carried | labels[source].categories, "lineage", "")
                        todo.append(child)

        flow(list(labels))
        weak = {}
        for table in self.ms.tables.values():
            for column in table.columns.values():
                key = (table.name, column.name)
                row, tag = self.catalog.get(key), column.tags.get("classification")
                if key in settled or key in labels:
                    continue
                if row and row.categories:
                    weak[key] = Label(row.categories, "candidate", row.steward)
                elif tag and tag != "none":
                    weak[key] = Label(frozenset([tag.upper()]), "tag", "classification")
        labels.update(weak)
        flow(list(weak))
        for key, label in labels.items():
            if label.source == "lineage":
                label.origin = ", ".join(sorted(f"{t}.{c}" for t, c in self.lineage[key] if (t, c) in labels))
        return labels


def sample_files() -> Files:
    def text(name: str) -> str:
        return (SAMPLES / name).read_text()

    return Files(sql=text(SQL_FILE), groups=text("groups.csv"), lineage=text("column_lineage.csv"),
                 columns=text("catalog_columns.csv"), requests=text("access_requests.csv"))


def rows(name: str, text: str):
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    want = HEADERS[name]
    at = None
    try:
        for cells in reader:
            cells = [c.strip() for c in cells]
            if not any(cells):
                continue
            if at is None:
                at = {h.lower(): i for i, h in enumerate(cells)}
                missing = [h for h in want if h not in at]
                if missing:
                    raise Unreadable(name, reader.line_num, f"the first line must name the column {missing[0]}")
                continue
            if len(cells) < len(at):
                raise Unreadable(name, reader.line_num, f"{len(cells)} values, but the first line names {len(at)}")
            yield reader.line_num, [cells[at[h]] for h in want]
    except csv.Error as e:
        raise Unreadable(name, reader.line_num, f"not readable as CSV: {e}") from None
    if at is None:
        raise Unreadable(name, 1, f"the first line must be {','.join(want)}")


def principal_name(file: str, line: int, name: str) -> str:
    """Names from a CSV end up inside backticks in the SQL this app writes, so none may close them."""
    if not name or "`" in name or not name.isprintable():
        raise Unreadable(file, line, f"{name!r} cannot be the name of a group or user")
    return name


def categories(text: str) -> frozenset[str]:
    return frozenset(c.strip().upper() for c in text.split(";") if c.strip() and c.strip().lower() != "none")


def load_case(files: Files, as_of: date) -> Case:
    try:
        return _load(files, as_of)
    except RecursionError:
        raise Unreadable(SQL_FILE, 1, "an expression is nested too deeply to read") from None


def _load(files: Files, as_of: date) -> Case:
    ms = read_sql(files.sql)
    if not ms.tables:
        raise Unreadable(SQL_FILE, 1, "no CREATE TABLE found, so there is nothing to review")

    members: dict[str, set[str]] = {}
    parents: dict[str, set[str]] = {}
    for line, (group, member) in rows("groups.csv", files.groups):
        group, member = principal_name("groups.csv", line, group), principal_name("groups.csv", line, member)
        members.setdefault(group, set()).add(member)
        parents.setdefault(member, set()).add(group)

    def column(name: str, line: int, table: str, col: str) -> tuple[str, str]:
        table, col = table.lower(), col.lower()
        if table not in ms.tables:
            raise Unreadable(name, line, f"{table or 'an empty table name'} is not in {SQL_FILE}")
        if col not in ms.tables[table].columns:
            raise Unreadable(name, line, f"{table} has no column {col or '(empty)'}")
        return table, col

    lineage: dict[tuple[str, str], set[tuple[str, str]]] = {}
    for line, (s_table, s_col, t_table, t_col) in rows("column_lineage.csv", files.lineage):
        source = column("column_lineage.csv", line, s_table, s_col)
        target = column("column_lineage.csv", line, t_table, t_col)
        if source != target:
            lineage.setdefault(target, set()).add(source)
    for table in ms.tables.values():
        for item in table.items.values():
            lineage.setdefault((table.name, item.name), set()).update(
                (table.source, c) for c in columns_in(item.expr))

    catalog: dict[tuple[str, str], CatalogRow] = {}
    products: dict[str, list[str]] = {}
    for line, (product, table, col, category, status, steward) in rows("catalog_columns.csv", files.columns):
        if not col:
            # A row without a column only says which product the table belongs to.
            table = table.lower()
            if table not in ms.tables:
                raise Unreadable("catalog_columns.csv", line, f"{table or 'an empty table name'} is not in {SQL_FILE}")
        else:
            key = column("catalog_columns.csv", line, table, col)
            table = key[0]
            accepted = status.lower() == "accepted"
            if accepted and not category:
                raise Unreadable("catalog_columns.csv", line, "an accepted row needs a category, or None")
            old = catalog.get(key)
            # The last accepted decision wins; a candidate never replaces one.
            if old is None or accepted or not old.accepted:
                catalog[key] = CatalogRow(product, *key, categories(category), accepted, steward, line)
        if product and table not in products.setdefault(product, []):
            products[product].append(table)

    approvals = []
    for line, (id_, asset, grantee, clear, status, expires, purpose) in rows("access_requests.csv", files.requests):
        asset = asset if asset in products else asset.lower()
        if asset not in products and asset not in ms.tables:
            raise Unreadable("access_requests.csv", line, f"{asset or 'an empty asset'} is neither a data product nor "
                             "a table")
        principal_name("access_requests.csv", line, grantee)
        if not id_:
            raise Unreadable("access_requests.csv", line, "a request_id is needed")
        try:
            until = date.fromisoformat(expires) if expires else None
        except ValueError:
            raise Unreadable("access_requests.csv", line, f"{expires} is not a date like 2027-03-31") from None
        approvals.append(Approval(id_, asset, grantee, categories(clear), status.lower() == "approved", status, until,
                                  purpose, line))

    case = Case(files, as_of, ms, parents, members, lineage, catalog, products, approvals)
    count = sum(len(t.columns) for t in ms.tables.values())
    if len(case.principals) > MAX_PRINCIPALS or count > MAX_COLUMNS:
        raise Unreadable(SQL_FILE, 1, f"{len(case.principals)} groups and people and {count} columns are too many: "
                         f"this app takes {MAX_PRINCIPALS} and {MAX_COLUMNS}")
    cells = len(case.principals) * (len(ms.tables) + sum(case.label(t.name, c) is not None
                                                         for t in ms.tables.values() for c in t.columns))
    if cells > MAX_CELLS:
        raise Unreadable(SQL_FILE, 1, f"{cells:,} pairs of a reader and a protected column are too many: this app takes "
                         f"{MAX_CELLS:,}. Keep only the products you want to decide on")
    for principal in case.principals:
        if principal != EVERYONE and principal not in members and principal not in parents:
            case.notes.append(f"{principal} is not in groups.csv, so its members are not known here.")
    for table in ms.tables.values():
        for level, name in (("schema", table.name.rsplit(".", 1)[0]), ("catalog", table.name.split(".")[0])):
            if (level, name) in ms.owners:
                owner = ms.owners[(level, name)][0]
                note = f"{owner} owns {level} {name} and can grant itself any table in it."
                if note not in case.notes:
                    case.notes.append(note)
    for level, name, who, privilege in ms.grants:
        if privilege == "MANAGE" and level != "function":
            what = "any table in it" if level != "table" else "SELECT on it"
            case.notes.append(f"{who} holds MANAGE on {level} {name} and can grant itself {what}.")
    return case
